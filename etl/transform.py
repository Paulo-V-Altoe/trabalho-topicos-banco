"""Etapa 3 do ETL: transformação do staging no modelo estrela, com o DuckDB.

    python etl/transform.py             dimensões, CAGED, RAIS e população
    python etl/transform.py --so caged  só uma parte (dims, caged, rais ou pop)

Lê o staging e as tabelas de referência e grava em DW_PARQUET:
  dimensões: dim_tempo, dim_uf, dim_localidade, dim_secao, dim_atividade,
             dim_ocupacao, dim_perfil, dim_tipo_mov, dim_porte
  fatos do CAGED (mensais):
    fato_mov_territorio: mês, município, seção e tipo de movimentação
    fato_mov_setor: mês, UF, classe CNAE e tipo
    fato_mov_ocupacao: mês, UF, família CBO e tipo
    fato_mov_perfil: mês, UF, perfil e tipo
  fatos da RAIS (anuais):
    fato_vinc_territorio: ano, município, classe CNAE e porte
    fato_vinc_ocupacao: ano, UF e família CBO
    fato_vinc_perfil: ano, UF, perfil e seção
  fato do IBGE: fato_populacao (ano e município)

Usamos várias fatos agregadas porque, no grão completo (mês, município, classe,
CBO, perfil e tipo), o CAGED teria uns 400 milhões de linhas. Cada fato guarda as
dimensões de um grupo de painéis, e todas usam as mesmas dimensões, então um
filtro no Power BI vale para todas.

Regras (os códigos estão em config/harmonizacao.py):
  - período de 2015 a 2024; o Novo CAGED só entra a partir de 2020 (FOR com
    competência anterior a 2020 é descartado para não somar com o legado);
  - FOR soma e EXC subtrai, na competência original;
  - sexo, raça, escolaridade, porte e tipo de movimentação são convertidos para
    os mesmos códigos no CAGED legado, na RAIS e no Novo CAGED;
  - o salário só entra nas médias se estiver entre 0,3 e 150 salários mínimos;
  - valores reais em R$ de dez/2024 pelo IPCA (CAGED usa o fator do mês e a RAIS
    o fator médio do ano);
  - o município de 6 dígitos do MTE vira o código de 7 dígitos do IBGE; código
    sem correspondência fica -1.
As contagens de cada passo vão para docs/log_transformacoes.md.
"""
import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import harmonizacao as H  # noqa: E402
from config.caminhos import DW_PARQUET, ETL_TMP, RAIZ, REFERENCIA, STAGING  # noqa: E402

LOG_MD = RAIZ / "docs" / "log_transformacoes.md"
_log: list[str] = []


def log(texto: str = ""):
    print(texto, flush=True)
    _log.append(texto)


def p(caminho: Path) -> str:
    return caminho.as_posix()


def conectar() -> duckdb.DuckDBPyConnection:
    ETL_TMP.mkdir(parents=True, exist_ok=True)
    DW_PARQUET.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET memory_limit='6GB'; SET temp_directory='{p(ETL_TMP / 'duckdb')}'; "
                "SET preserve_insertion_order=false")
    for nome in ("ipca", "municipios", "populacao", "cnae", "cbo"):
        con.execute(f"CREATE OR REPLACE TABLE ref_{nome} AS SELECT * FROM "
                    f"read_csv('{p(REFERENCIA / (nome + '.csv'))}', header=true, all_varchar=true)")
    return con


def gravar(con, nome: str, sql: str, ordem: str | None = None) -> int:
    destino = DW_PARQUET / f"{nome}.parquet"
    ordem_sql = f" ORDER BY {ordem}" if ordem else ""
    con.execute(f"COPY ({sql}{ordem_sql}) TO '{p(destino)}' (FORMAT parquet, COMPRESSION zstd)")
    n = con.execute(f"SELECT count(*) FROM '{p(destino)}'").fetchone()[0]
    con.execute(f"CREATE OR REPLACE VIEW {nome} AS SELECT * FROM '{p(destino)}'")
    log(f"| `{nome}` | {n:,} |".replace(",", "."))
    return n


def valores(linhas: list[tuple]) -> str:
    def lit(v):
        if v is None:
            return "NULL"
        if isinstance(v, str):
            return "'" + v.replace("'", "''") + "'"
        return str(v)
    return "VALUES " + ", ".join("(" + ", ".join(lit(v) for v in l) + ")" for l in linhas)


# Dimensões
def dimensoes(con):
    log("\n## Dimensões\n")
    log("| Tabela | Linhas |\n|---|---:|")
    meses = "['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez']"
    gravar(con, "dim_tempo", f"""
        SELECT competencia::INT AS sk_tempo,
               make_date(competencia::INT // 100, competencia::INT % 100, 1) AS data,
               competencia::INT // 100 AS ano,
               CASE WHEN competencia::INT % 100 <= 6 THEN 1 ELSE 2 END AS semestre,
               (competencia::INT % 100 + 2) // 3 AS trimestre,
               competencia::INT % 100 AS mes,
               {meses}[competencia::INT % 100] AS nome_mes,
               {meses}[competencia::INT % 100] || '/' || (competencia::INT // 100) AS mes_ano,
               indice::DOUBLE AS ipca_indice,
               fator_real_dez2024::DOUBLE AS fator_real_dez2024,
               CASE WHEN competencia::INT < 202001 THEN 'CAGED legado' ELSE 'Novo CAGED (eSocial)' END AS metodologia_caged,
               competencia::INT >= 201711 AS pos_reforma_trabalhista,
               competencia::INT BETWEEN 202003 AND 202112 AS periodo_pandemia
        FROM ref_ipca
        WHERE competencia::INT BETWEEN {H.ANO_INI}01 AND {H.ANO_FIM}12""", "sk_tempo")

    gravar(con, "dim_uf", f"""
        SELECT DISTINCT cod_uf::INT AS sk_uf, uf AS sigla_uf, nome_uf,
               cod_regiao::INT AS cod_regiao, regiao FROM ref_municipios
        UNION ALL SELECT -1, 'NI', 'Não informado', -1, 'Não informado'""", "sk_uf")

    gravar(con, "dim_localidade", """
        SELECT cod_ibge7::INT AS sk_localidade, cod_ibge7::INT AS cod_ibge7,
               cod_ibge6::INT AS cod_ibge6, municipio,
               cod_uf::INT AS sk_uf, uf AS sigla_uf, nome_uf, regiao,
               municipio || ' (' || uf || ')' AS municipio_uf
        FROM ref_municipios
        UNION ALL SELECT -1, -1, -1, 'Não informado', -1, 'NI', 'Não informado',
                         'Não informado', 'Não informado'""", "sk_localidade")

    gravar(con, "dim_secao", """
        SELECT DISTINCT ascii(cnae_secao) - 64 AS sk_secao, cnae_secao AS cod_secao, secao
        FROM ref_cnae
        UNION ALL SELECT -1, '-', 'Não informada'""", "sk_secao")

    gravar(con, "dim_atividade", """
        SELECT cnae_classe::INT AS sk_atividade, cnae_classe AS cod_classe, classe,
               cnae_grupo AS cod_grupo, grupo, cnae_divisao AS cod_divisao, divisao,
               ascii(cnae_secao) - 64 AS sk_secao, cnae_secao AS cod_secao, secao
        FROM ref_cnae
        UNION ALL SELECT -1, '-', 'Não informada', '-', 'Não informado', '-',
                         'Não informada', -1, '-', 'Não informada'""", "sk_atividade")

    gg = valores([(k, v) for k, v in H.CBO_GRANDE_GRUPO.items()])
    gravar(con, "dim_ocupacao", f"""
        WITH f AS (
          SELECT cbo_familia, arg_min(ocupacao, cbo) AS ocupacao_exemplo, count(*) AS qtd_ocupacoes
          FROM ref_cbo GROUP BY cbo_familia)
        SELECT cbo_familia::INT AS sk_ocupacao, cbo_familia AS cod_familia,
               'Família ' || cbo_familia || ' (ex.: ' || ocupacao_exemplo || ')' AS familia,
               ocupacao_exemplo, qtd_ocupacoes::INT AS qtd_ocupacoes,
               left(cbo_familia, 2) AS cod_subgrupo_principal,
               left(cbo_familia, 1)::INT AS cod_grande_grupo, gg.nome AS grande_grupo
        FROM f JOIN ({gg}) gg(cod, nome) ON gg.cod = left(cbo_familia, 1)::INT
        UNION ALL SELECT -1, '-', 'Não informada', 'Não informada', 0, '-', -1, 'Não informado'""",
           "sk_ocupacao")

    sx = valores(list(H.SEXO.items()))
    fx = valores([(c, r) for c, r, *_ in H.FAIXA_ETARIA] + [(-1, "Não informada")])
    rc = valores(list(H.RACA.items()))
    es = valores(list(H.ESCOLARIDADE.items()))
    gravar(con, "dim_perfil", f"""
        SELECT (s.c + 1) * 1000 + (f.c + 1) * 100 + (r.c + 1) * 10 + (e.c + 1) AS sk_perfil,
               s.c AS cod_sexo, s.n AS sexo, f.c AS cod_faixa_etaria, f.n AS faixa_etaria,
               r.c AS cod_raca_cor, r.n AS raca_cor, e.c AS cod_escolaridade, e.n AS escolaridade
        FROM ({sx}) s(c, n), ({fx}) f(c, n), ({rc}) r(c, n), ({es}) e(c, n)""", "sk_perfil")

    gravar(con, "dim_tipo_mov", f"""
        SELECT c AS sk_tipo_mov, g AS grupo, d AS tipo_movimentacao,
               leg AS cod_caged_legado, novo AS cod_novo_caged
        FROM ({valores(H.TIPO_MOV)}) t(c, g, d, leg, novo)""", "sk_tipo_mov")

    gravar(con, "dim_porte", f"SELECT c AS sk_porte, n AS porte FROM ({valores(list(H.PORTE.items()))}) t(c, n)",
           "sk_porte")


def _views_auxiliares(con):
    for nome in ("dim_tempo", "dim_atividade", "dim_ocupacao"):
        con.execute(f"CREATE OR REPLACE VIEW {nome} AS SELECT * FROM '{p(DW_PARQUET / (nome + '.parquet'))}'")
    con.execute("""CREATE OR REPLACE TABLE map_mun AS
                   SELECT cod_ibge6::INT AS cod_ibge6, cod_ibge7::INT AS cod_ibge7, cod_uf::INT AS cod_uf
                   FROM ref_municipios""")


def _sm_sql(ano_expr: str) -> str:
    return H.case_sql(ano_expr, H.SALARIO_MINIMO, "NULL")


def _perfil_sql(sexo: str, idade: str, raca: str, esc: str) -> str:
    fx = " ".join(f"WHEN {idade} BETWEEN {mn} AND {mx} THEN {c}" for c, _, mn, mx in H.FAIXA_ETARIA)
    faixa = f"(CASE {fx} ELSE -1 END)"
    e = H.case_sql(esc, H.ESCOLARIDADE_DE)
    return f"(({sexo}) + 1) * 1000 + ({faixa} + 1) * 100 + (({raca}) + 1) * 10 + ({e} + 1)"


# CAGED
def caged(con):
    _views_auxiliares(con)
    leg = {t[3]: t[0] for t in H.TIPO_MOV if t[3] is not None}
    novo = {t[4]: t[0] for t in H.TIPO_MOV if t[4] is not None}
    ignorado = "(CASE WHEN saldo > 0 THEN 6 ELSE 21 END)"
    tipo = (f"CASE WHEN legado THEN {H.case_sql('tipo_mov', leg, ignorado)} "
            f"ELSE {H.case_sql('tipo_mov', novo, ignorado)} END")
    sexo = (f"CASE WHEN legado THEN {H.case_sql('sexo', H.SEXO_LEGADO_RAIS)} "
            f"ELSE {H.case_sql('sexo', H.SEXO_NOVO)} END")
    raca = (f"CASE WHEN legado THEN {H.case_sql('raca_cor', H.RACA_LEGADO_RAIS)} "
            f"ELSE {H.case_sql('raca_cor', H.RACA_NOVO)} END")
    perfil = _perfil_sql(sexo, "idade", raca, "escolaridade")
    sm = _sm_sql("competencia // 100")

    log("\n## CAGED: movimentações\n")
    t0 = time.time()
    bruto = f"""
        SELECT *, tipo_arquivo = 'EST' AS legado
        FROM read_parquet('{p(STAGING)}/caged/*/*.parquet', hive_partitioning = false)"""
    total, fora = con.execute(f"""
        SELECT count(*), count(*) FILTER (WHERE NOT (competencia BETWEEN {H.ANO_INI}01 AND {H.ANO_FIM}12
                                               AND (legado OR competencia >= 202001)))
        FROM ({bruto})""").fetchone()
    log(f"- Linhas no staging do CAGED: {total:,}".replace(",", "."))
    log(f"- Descartadas por competência fora de 2015–2024 (inclui 2014) ou FOR do Novo CAGED "
        f"com competência anterior a 2020: {fora:,}".replace(",", "."))

    harmonizado = ETL_TMP / "caged_harmonizado.parquet"
    con.execute(f"""
        COPY (
          SELECT b.competencia AS sk_tempo,
                 CASE WHEN b.tipo_arquivo = 'EXC' THEN -1 ELSE 1 END AS sinal,
                 CASE WHEN b.uf BETWEEN 11 AND 53 THEN b.uf ELSE -1 END AS sk_uf,
                 coalesce(m.cod_ibge7, -1) AS sk_localidade,
                 coalesce(a.sk_atividade, -1) AS sk_atividade,
                 coalesce(a.sk_secao, -1) AS sk_secao,
                 coalesce(o.sk_ocupacao, -1) AS sk_ocupacao,
                 {tipo} AS sk_tipo_mov,
                 {perfil} AS sk_perfil,
                 b.saldo,
                 b.saldo > 0 AS admissao,
                 b.salario,
                 b.saldo > 0 AND b.salario BETWEEN {H.SM_MIN} * {sm} AND {H.SM_MAX} * {sm} AS salario_valido,
                 t.fator_real_dez2024 AS fator,
                 coalesce(b.intermitente, 0) = 1 AS intermitente,
                 coalesce(b.parcial, 0) = 1 AS parcial,
                 b.tipo_arquivo
          FROM ({bruto}) b
          LEFT JOIN map_mun m ON m.cod_ibge6 = b.mun6
          LEFT JOIN dim_atividade a ON a.cod_classe = b.cnae_classe
          LEFT JOIN dim_ocupacao o ON o.cod_familia = left(b.cbo, 4)
          JOIN dim_tempo t ON t.sk_tempo = b.competencia
          WHERE b.competencia BETWEEN {H.ANO_INI}01 AND {H.ANO_FIM}12
            AND (b.legado OR b.competencia >= 202001)
        ) TO '{p(harmonizado)}' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"CREATE OR REPLACE VIEW mov AS SELECT * FROM '{p(harmonizado)}'")
    log(f"- Harmonização gravada em {time.time() - t0:.0f} s")

    q = con.execute("""
        SELECT count(*),
               count(*) FILTER (WHERE tipo_arquivo = 'FOR'), count(*) FILTER (WHERE tipo_arquivo = 'EXC'),
               count(*) FILTER (WHERE sk_localidade = -1), count(*) FILTER (WHERE sk_atividade = -1),
               count(*) FILTER (WHERE sk_ocupacao = -1), count(*) FILTER (WHERE sk_tipo_mov IN (6, 21)),
               count(*) FILTER (WHERE admissao), count(*) FILTER (WHERE admissao AND NOT salario_valido)
        FROM mov""").fetchone()
    n = q[0]
    pct = lambda x: f"{x:,} ({x / n:.2%})".replace(",", "X").replace(".", ",").replace("X", ".")
    log(f"- Linhas harmonizadas: {n:,}".replace(",", "."))
    log(f"- Declarações fora do prazo (FOR, somam): {pct(q[1])}; exclusões (EXC, subtraem): {pct(q[2])}")
    log(f"- Município sem correspondência no IBGE → -1: {pct(q[3])}")
    log(f"- Classe CNAE sem correspondência → -1: {pct(q[4])}")
    log(f"- Família CBO sem correspondência → -1: {pct(q[5])}")
    log(f"- Tipo de movimentação ignorado: {pct(q[6])}")
    log(f"- Admissões com salário fora de [{H.SM_MIN}; {H.SM_MAX}] SM, excluídas das médias: "
        f"{q[8]:,} de {q[7]:,} ({q[8] / q[7]:.2%})".replace(",", "X").replace(".", ",").replace("X", "."))

    medidas = """
        sum(sinal)::BIGINT AS qtd_movimentacoes,
        sum(sinal * admissao::INT)::BIGINT AS qtd_admissoes,
        sum(sinal * (NOT admissao)::INT)::BIGINT AS qtd_desligamentos,
        sum(sinal * saldo)::BIGINT AS saldo,
        sum(sinal * salario_valido::INT)::BIGINT AS qtd_salario_valido,
        round(sum(CASE WHEN salario_valido THEN sinal * salario ELSE 0 END), 2) AS soma_salario_nominal,
        round(sum(CASE WHEN salario_valido THEN sinal * salario * fator ELSE 0 END), 2) AS soma_salario_real,
        sum(sinal * (admissao AND intermitente)::INT)::BIGINT AS qtd_adm_intermitente,
        sum(sinal * (admissao AND parcial)::INT)::BIGINT AS qtd_adm_parcial"""
    log("\n| Fato do CAGED | Linhas |\n|---|---:|")
    for nome, chaves in [("fato_mov_territorio", "sk_tempo, sk_localidade, sk_secao, sk_tipo_mov"),
                         ("fato_mov_setor", "sk_tempo, sk_uf, sk_atividade, sk_tipo_mov"),
                         ("fato_mov_ocupacao", "sk_tempo, sk_uf, sk_ocupacao, sk_tipo_mov"),
                         ("fato_mov_perfil", "sk_tempo, sk_uf, sk_perfil, sk_tipo_mov")]:
        gravar(con, nome, f"SELECT {chaves}, {medidas} FROM mov GROUP BY {chaves}", chaves)

    log("\n**Saldo anual (admissões − desligamentos, com FOR e EXC no Novo CAGED):**\n")
    log("| Ano | Admissões | Desligamentos | Saldo |\n|---|---:|---:|---:|")
    for ano, a, d, s in con.execute("""
            SELECT sk_tempo // 100, sum(qtd_admissoes), sum(qtd_desligamentos), sum(saldo)
            FROM fato_mov_setor GROUP BY 1 ORDER BY 1""").fetchall():
        log(f"| {ano} | {a:,} | {d:,} | {s:+,} |".replace(",", "."))
    log("""
**Como comparar com os números oficiais do MTE:**

- *2015–2019 (CAGED legado):* os arquivos CAGEDEST trazem só as declarações
  entregues no prazo. O saldo do DW é a série **sem ajustes**, igual à soma dos
  saldos mensais divulgados (2019: +559.626). O saldo anual mais citado
  (2019: +644.079) é a série **com ajustes**, que inclui declarações fora do
  prazo, publicadas em arquivos separados (CAGED Ajustes) que não fazem parte
  desta base.
- *2020–2024 (Novo CAGED):* os arquivos FOR (fora do prazo) e EXC (exclusões)
  já estão incorporados, então o saldo é o **revisado**. Em 2020 o valor
  divulgado na época era +142.690. As declarações atrasadas
  (FOR: −322.302) e as exclusões (EXC: −39.112) levaram a −190.148, e o
  MTE também revisou 2020 para negativo.
- As duas metodologias não são comparáveis diretamente (quebra de série em
  2020). A dimensão tempo traz a coluna `metodologia_caged` para separar os
  períodos no BI.""")


# RAIS
def rais(con):
    _views_auxiliares(con)
    sexo = H.case_sql("sexo", H.SEXO_LEGADO_RAIS)
    raca = H.case_sql("raca_cor", H.RACA_LEGADO_RAIS)
    perfil = _perfil_sql(sexo, "idade", raca, "escolaridade")
    porte = H.case_sql("tam_estab", H.PORTE_NOVO_RAIS)

    log("\n## RAIS: vínculos\n")
    t0 = time.time()
    bruto = f"""SELECT * FROM read_parquet('{p(STAGING)}/rais/*/*.parquet', hive_partitioning = false)
                WHERE ano BETWEEN {H.ANO_INI} AND {H.ANO_FIM}"""
    harmonizado = ETL_TMP / "rais_harmonizado.parquet"
    # média muito maior que a remuneração de dezembro indica erro no campo de média
    inconsistente = (f"(coalesce(b.remun_dez_nom, 0) > 0 "
                     f"AND b.remun_media_nom > {H.RAZAO_MEDIA_DEZ} * b.remun_dez_nom)")
    con.execute(f"""
        COPY (
          WITH fator AS (SELECT ano, avg(fator_real_dez2024) AS f FROM dim_tempo GROUP BY ano)
          SELECT b.ano::INT * 100 + 12 AS sk_tempo,
                 coalesce(m.cod_uf, CASE WHEN b.mun6 // 10000 BETWEEN 11 AND 53 THEN b.mun6 // 10000 ELSE -1 END) AS sk_uf,
                 coalesce(m.cod_ibge7, -1) AS sk_localidade,
                 coalesce(a.sk_atividade, -1) AS sk_atividade,
                 coalesce(a.sk_secao, -1) AS sk_secao,
                 coalesce(o.sk_ocupacao, -1) AS sk_ocupacao,
                 {porte} AS sk_porte,
                 {perfil} AS sk_perfil,
                 b.vinculo_ativo_3112 = 1 AS ativo,
                 b.vinculo_ativo_3112 = 1 AND b.remun_media_nom > 0
                   AND b.remun_media_sm BETWEEN {H.SM_MIN} AND {H.SM_MAX}
                   AND NOT {inconsistente} AS remun_valida,
                 b.vinculo_ativo_3112 = 1 AND {inconsistente} AS remun_inconsistente,
                 b.remun_media_nom, fator.f AS fator,
                 b.tempo_emprego,
                 b.mes_admissao BETWEEN 1 AND 12 AS admitido_ano,
                 coalesce(b.motivo_desligamento, 0) <> 0 AS desligado,
                 b.motivo_desligamento IN {H.DESLIG_A_PEDIDO} AS deslig_a_pedido,
                 b.motivo_desligamento IN {H.DESLIG_EMPREGADOR} AS deslig_empregador,
                 coalesce(b.intermitente, 0) = 1 AS intermitente,
                 coalesce(b.parcial, 0) = 1 AS parcial
          FROM ({bruto}) b
          JOIN fator ON fator.ano = b.ano
          LEFT JOIN map_mun m ON m.cod_ibge6 = b.mun6
          LEFT JOIN dim_atividade a ON a.cod_classe = b.cnae_classe
          LEFT JOIN dim_ocupacao o ON o.cod_familia = left(b.cbo, 4)
        ) TO '{p(harmonizado)}' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"CREATE OR REPLACE VIEW vinc AS SELECT * FROM '{p(harmonizado)}'")
    log(f"- Harmonização gravada em {time.time() - t0:.0f} s")
    q = con.execute("""
        SELECT count(*), count(*) FILTER (WHERE ativo),
               count(*) FILTER (WHERE sk_localidade = -1), count(*) FILTER (WHERE sk_atividade = -1),
               count(*) FILTER (WHERE sk_ocupacao = -1),
               count(*) FILTER (WHERE ativo AND NOT remun_valida),
               count(*) FILTER (WHERE remun_inconsistente)
        FROM vinc""").fetchone()
    n = q[0]
    pct = lambda x, base=n: f"{x:,} ({x / base:.2%})".replace(",", "X").replace(".", ",").replace("X", ".")
    log(f"- Vínculos 2015–2024: {n:,}; ativos em 31/12: {q[1]:,}".replace(",", "."))
    log(f"- Município sem correspondência → -1: {pct(q[2])}")
    log(f"- Classe CNAE sem correspondência → -1: {pct(q[3])}")
    log(f"- Família CBO sem correspondência → -1: {pct(q[4])}")
    log(f"- Ativos com remuneração zerada ou fora de [{H.SM_MIN}; {H.SM_MAX}] SM, fora das médias: "
        f"{pct(q[5], q[1])}")
    log(f"  - dos quais com média > {H.RAZAO_MEDIA_DEZ}× a remuneração de dezembro (erro na origem, "
        f"concentrado na RAIS 2022): {pct(q[6], q[1])}")
    for ano, k in con.execute("SELECT sk_tempo // 100, count(*) FROM vinc WHERE remun_inconsistente "
                              "GROUP BY 1 ORDER BY 1").fetchall():
        log(f"    - {ano}: {k:,}".replace(",", "."))

    medidas = """
        count(*)::BIGINT AS qtd_vinculos,
        count(*) FILTER (WHERE ativo)::BIGINT AS qtd_ativos_3112,
        count(*) FILTER (WHERE remun_valida)::BIGINT AS qtd_remun_valida,
        round(sum(CASE WHEN remun_valida THEN remun_media_nom ELSE 0 END), 2) AS soma_remun_nominal,
        round(sum(CASE WHEN remun_valida THEN remun_media_nom * fator ELSE 0 END), 2) AS soma_remun_real,
        round(sum(CASE WHEN ativo THEN coalesce(tempo_emprego, 0) ELSE 0 END), 1) AS soma_tempo_emprego_ativos,
        count(*) FILTER (WHERE admitido_ano)::BIGINT AS qtd_admitidos_ano,
        count(*) FILTER (WHERE desligado)::BIGINT AS qtd_desligados,
        count(*) FILTER (WHERE deslig_a_pedido)::BIGINT AS qtd_deslig_a_pedido,
        count(*) FILTER (WHERE deslig_empregador)::BIGINT AS qtd_deslig_empregador,
        count(*) FILTER (WHERE ativo AND intermitente)::BIGINT AS qtd_ativos_intermitente,
        count(*) FILTER (WHERE ativo AND parcial)::BIGINT AS qtd_ativos_parcial"""
    log("\n| Fato da RAIS | Linhas |\n|---|---:|")
    for nome, chaves in [("fato_vinc_territorio", "sk_tempo, sk_localidade, sk_atividade, sk_porte"),
                         ("fato_vinc_ocupacao", "sk_tempo, sk_uf, sk_ocupacao"),
                         ("fato_vinc_perfil", "sk_tempo, sk_uf, sk_perfil, sk_secao")]:
        gravar(con, nome, f"SELECT {chaves}, {medidas} FROM vinc GROUP BY {chaves}", chaves)

    log("\n**Estoque de vínculos ativos em 31/12:**\n")
    log("| Ano | Vínculos ativos | Remuneração média real (R$ dez/2024) |\n|---|---:|---:|")
    for ano, a, r in con.execute("""
            SELECT sk_tempo // 100, sum(qtd_ativos_3112), sum(soma_remun_real) / sum(qtd_remun_valida)
            FROM fato_vinc_territorio GROUP BY 1 ORDER BY 1""").fetchall():
        log(f"| {ano} | {a:,} | {r:,.2f} |".replace(",", "X").replace(".", ",").replace("X", "."))


# População
def populacao(con):
    log("\n## IBGE: população\n")
    log("| Tabela | Linhas |\n|---|---:|")
    gravar(con, "fato_populacao", f"""
        SELECT ano::INT * 100 + 12 AS sk_tempo, cod_ibge7::INT AS sk_localidade,
               populacao::BIGINT AS populacao, fonte
        FROM ref_populacao
        WHERE ano::INT BETWEEN {H.ANO_INI} AND {H.ANO_FIM} AND populacao IS NOT NULL""",
           "sk_tempo, sk_localidade")


PARTES = {"dims": dimensoes, "caged": caged, "rais": rais, "pop": populacao}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--so", choices=list(PARTES), action="append", help="roda só esta parte")
    args = ap.parse_args()
    partes = args.so or list(PARTES)
    if "dims" not in partes and not (DW_PARQUET / "dim_tempo.parquet").exists():
        partes = ["dims"] + partes

    t0 = time.time()
    con = conectar()
    _log.append(f"# Log das transformações\n\nGerado por `etl/transform.py` em "
                f"{datetime.now():%d/%m/%Y %H:%M}. Período: {H.ANO_INI}–{H.ANO_FIM}. "
                f"Saída: `{DW_PARQUET}`.")
    for nome in partes:
        PARTES[nome](con)
    log(f"\nTempo total: {(time.time() - t0) / 60:.1f} min")
    if set(partes) == set(PARTES):
        LOG_MD.write_text("\n".join(_log) + "\n", encoding="utf-8")
        print(f"log gravado em {LOG_MD}")


if __name__ == "__main__":
    main()
