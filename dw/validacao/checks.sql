-- Validações do Data Warehouse, rodadas com: python etl/load.py --validar
-- Cada consulta tem um comentário de título antes e termina com ";".
-- O resultado vai para dw/validacao/resultado.md.
-- Não há consulta de chave órfã porque as chaves estrangeiras de
-- 03_chaves_indices.sql já impedem a carga nesse caso.

-- Linhas por tabela (contagem exata; deve bater com o Parquet)
SELECT 'dim_tempo' AS tabela, count(*) AS linhas FROM dw.dim_tempo
UNION ALL SELECT 'dim_uf' AS tabela, count(*) AS linhas FROM dw.dim_uf
UNION ALL SELECT 'dim_localidade' AS tabela, count(*) AS linhas FROM dw.dim_localidade
UNION ALL SELECT 'dim_secao' AS tabela, count(*) AS linhas FROM dw.dim_secao
UNION ALL SELECT 'dim_atividade' AS tabela, count(*) AS linhas FROM dw.dim_atividade
UNION ALL SELECT 'dim_ocupacao' AS tabela, count(*) AS linhas FROM dw.dim_ocupacao
UNION ALL SELECT 'dim_perfil' AS tabela, count(*) AS linhas FROM dw.dim_perfil
UNION ALL SELECT 'dim_tipo_mov' AS tabela, count(*) AS linhas FROM dw.dim_tipo_mov
UNION ALL SELECT 'dim_porte' AS tabela, count(*) AS linhas FROM dw.dim_porte
UNION ALL SELECT 'fato_mov_territorio' AS tabela, count(*) AS linhas FROM dw.fato_mov_territorio
UNION ALL SELECT 'fato_mov_setor' AS tabela, count(*) AS linhas FROM dw.fato_mov_setor
UNION ALL SELECT 'fato_mov_ocupacao' AS tabela, count(*) AS linhas FROM dw.fato_mov_ocupacao
UNION ALL SELECT 'fato_mov_perfil' AS tabela, count(*) AS linhas FROM dw.fato_mov_perfil
UNION ALL SELECT 'fato_vinc_territorio' AS tabela, count(*) AS linhas FROM dw.fato_vinc_territorio
UNION ALL SELECT 'fato_vinc_ocupacao' AS tabela, count(*) AS linhas FROM dw.fato_vinc_ocupacao
UNION ALL SELECT 'fato_vinc_perfil' AS tabela, count(*) AS linhas FROM dw.fato_vinc_perfil
UNION ALL SELECT 'fato_populacao' AS tabela, count(*) AS linhas FROM dw.fato_populacao;

-- Todos os anos de 2015 a 2024 presentes em cada fonte
SELECT t.ano,
       (SELECT count(DISTINCT f.sk_tempo) FROM dw.fato_mov_setor f WHERE f.sk_tempo / 100 = t.ano) AS meses_caged,
       (SELECT count(*) > 0 FROM dw.fato_vinc_ocupacao f WHERE f.sk_tempo / 100 = t.ano) AS tem_rais,
       (SELECT count(*) FROM dw.fato_populacao f WHERE f.sk_tempo / 100 = t.ano) AS municipios_pop
FROM (SELECT DISTINCT ano FROM dw.dim_tempo) t ORDER BY t.ano;

-- Saldo anual do CAGED (compare com o divulgado pelo MTE; no CAGED legado faltam as declarações fora do prazo)
SELECT sk_tempo / 100 AS ano, sum(qtd_admissoes) AS admissoes,
       sum(qtd_desligamentos) AS desligamentos, sum(saldo) AS saldo
FROM dw.fato_mov_setor GROUP BY 1 ORDER BY 1;

-- As quatro fatos do CAGED somam o mesmo saldo (consistência entre agregações)
SELECT 'territorio' AS fato, sum(saldo) AS saldo_total, sum(qtd_movimentacoes) AS movimentacoes FROM dw.fato_mov_territorio
UNION ALL SELECT 'setor', sum(saldo), sum(qtd_movimentacoes) FROM dw.fato_mov_setor
UNION ALL SELECT 'ocupacao', sum(saldo), sum(qtd_movimentacoes) FROM dw.fato_mov_ocupacao
UNION ALL SELECT 'perfil', sum(saldo), sum(qtd_movimentacoes) FROM dw.fato_mov_perfil;

-- As três fatos da RAIS somam o mesmo estoque
SELECT 'territorio' AS fato, sum(qtd_ativos_3112) AS ativos, sum(qtd_vinculos) AS vinculos FROM dw.fato_vinc_territorio
UNION ALL SELECT 'ocupacao', sum(qtd_ativos_3112), sum(qtd_vinculos) FROM dw.fato_vinc_ocupacao
UNION ALL SELECT 'perfil', sum(qtd_ativos_3112), sum(qtd_vinculos) FROM dw.fato_vinc_perfil;

-- Estoque em 31/12 e remuneração média real por ano (RAIS)
SELECT sk_tempo / 100 AS ano, sum(qtd_ativos_3112) AS vinculos_ativos,
       round(sum(soma_remun_real) / nullif(sum(qtd_remun_valida), 0), 2) AS remun_media_real
FROM dw.fato_vinc_territorio GROUP BY 1 ORDER BY 1;

-- Participação de "Não informado" (-1) por dimensão
SELECT 'CAGED localidade' AS dimensao,
       round(100.0 * sum(qtd_movimentacoes) FILTER (WHERE sk_localidade = -1) / sum(qtd_movimentacoes), 3) AS pct
FROM dw.fato_mov_territorio
UNION ALL SELECT 'CAGED atividade', round(100.0 * sum(qtd_movimentacoes) FILTER (WHERE sk_atividade = -1) / sum(qtd_movimentacoes), 3) FROM dw.fato_mov_setor
UNION ALL SELECT 'CAGED ocupação', round(100.0 * sum(qtd_movimentacoes) FILTER (WHERE sk_ocupacao = -1) / sum(qtd_movimentacoes), 3) FROM dw.fato_mov_ocupacao
UNION ALL SELECT 'RAIS localidade', round(100.0 * sum(qtd_vinculos) FILTER (WHERE sk_localidade = -1) / sum(qtd_vinculos), 3) FROM dw.fato_vinc_territorio
UNION ALL SELECT 'RAIS ocupação', round(100.0 * sum(qtd_vinculos) FILTER (WHERE sk_ocupacao = -1) / sum(qtd_vinculos), 3) FROM dw.fato_vinc_ocupacao;

-- Empregos formais por mil habitantes, por UF, em 2024 (KPI que cruza RAIS e IBGE)
SELECT l.sigla_uf, sum(v.ativos) AS vinculos_ativos, sum(p.populacao) AS populacao,
       round(1000.0 * sum(v.ativos) / sum(p.populacao), 1) AS empregos_por_mil_hab
FROM dw.fato_populacao p
JOIN dw.dim_localidade l USING (sk_localidade)
LEFT JOIN (SELECT sk_localidade, sum(qtd_ativos_3112) AS ativos FROM dw.fato_vinc_territorio
           WHERE sk_tempo = 202412 GROUP BY 1) v USING (sk_localidade)
WHERE p.sk_tempo = 202412
GROUP BY l.sigla_uf ORDER BY empregos_por_mil_hab DESC;
