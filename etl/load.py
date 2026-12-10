"""Etapa 4 do ETL: carga do Data Warehouse no PostgreSQL.

    python etl/load.py              cria o banco se faltar, recria o esquema dw e carrega tudo
    python etl/load.py --validar    só roda as validações de dw/validacao/checks.sql

A conexão usa PG_HOST, PG_PORT, PG_DB, PG_USER e PG_PASSWORD do local.env ou de
variáveis de ambiente. Padrões: localhost, 5432, dw_mercado_trabalho, postgres.

A carga é sempre completa e pode ser repetida, porque o esquema é recriado:
  1. cria o banco PG_DB se ele não existir;
  2. roda dw/ddl/01_dimensoes.sql e 02_fatos.sql, que recriam o esquema dw vazio;
  3. para cada tabela, o DuckDB exporta o Parquet de DW_PARQUET para um CSV
     temporário e o PostgreSQL lê esse CSV com COPY;
  4. confere se o número de linhas do Parquet é igual ao do PostgreSQL;
  5. roda dw/ddl/03_chaves_indices.sql, que cria chaves e índices e falha se
     houver chave órfã;
  6. roda dw/validacao/checks.sql e grava o resultado em dw/validacao/resultado.md.
"""
import argparse
import os
import re
import sys
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import duckdb
import psycopg2
from psycopg2 import sql

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config.caminhos import _ENV, DW_PARQUET, ETL_TMP, RAIZ  # noqa: E402

DDL = RAIZ / "dw" / "ddl"
VALIDACAO = RAIZ / "dw" / "validacao"

DIMENSOES = ["dim_tempo", "dim_uf", "dim_localidade", "dim_secao", "dim_atividade",
             "dim_ocupacao", "dim_perfil", "dim_tipo_mov", "dim_porte"]
FATOS = ["fato_mov_territorio", "fato_mov_setor", "fato_mov_ocupacao", "fato_mov_perfil",
         "fato_vinc_territorio", "fato_vinc_ocupacao", "fato_vinc_perfil", "fato_populacao"]


def cfg(chave: str, padrao: str | None = None) -> str | None:
    return os.environ.get(chave) or _ENV.get(chave) or padrao


def conexao(banco: str | None = None):
    senha = cfg("PG_PASSWORD")
    if not senha:
        sys.exit("Falta PG_PASSWORD: acrescente as linhas PG_* ao etl/config/local.env "
                 "(veja local.env.exemplo).")
    return psycopg2.connect(host=cfg("PG_HOST", "localhost"), port=cfg("PG_PORT", "5432"),
                            dbname=banco or cfg("PG_DB", "dw_mercado_trabalho"),
                            user=cfg("PG_USER", "postgres"), password=senha)


def criar_banco():
    nome = cfg("PG_DB", "dw_mercado_trabalho")
    con = conexao("postgres")
    con.autocommit = True
    with con.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (nome,))
        if not cur.fetchone():
            cur.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(sql.Identifier(nome)))
            print(f"banco {nome} criado")
    con.close()


def executar_arquivo(con, arquivo: Path):
    t0 = time.time()
    with con.cursor() as cur:
        cur.execute(arquivo.read_text(encoding="utf-8"))
    con.commit()
    print(f"{arquivo.name:28} ok ({time.time() - t0:.0f} s)")


def carregar_tabela(con, duck, tabela: str) -> int:
    parquet = DW_PARQUET / f"{tabela}.parquet"
    if not parquet.exists():
        sys.exit(f"Falta {parquet}: rode antes python etl/transform.py")
    csv = ETL_TMP / f"{tabela}.csv"
    with con.cursor() as cur:
        cur.execute("SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = 'dw' AND table_name = %s ORDER BY ordinal_position", (tabela,))
        colunas = [r[0] for r in cur.fetchall()]
    lista = ", ".join(f'"{c}"' for c in colunas)
    t0 = time.time()
    duck.execute(f"COPY (SELECT {lista} FROM '{parquet.as_posix()}') TO '{csv.as_posix()}' "
                 "(HEADER, DELIMITER ',')")
    esperado = duck.execute(f"SELECT count(*) FROM '{parquet.as_posix()}'").fetchone()[0]
    with con.cursor() as cur, open(csv, "r", encoding="utf-8") as f:
        cur.copy_expert(f"COPY dw.{tabela} ({lista}) FROM STDIN WITH (FORMAT csv, HEADER true)", f)
        cur.execute(f"SELECT count(*) FROM dw.{tabela}")
        carregado = cur.fetchone()[0]
    con.commit()
    csv.unlink(missing_ok=True)
    status = "ok" if carregado == esperado else f"DIVERGENTE (parquet {esperado:,})"
    print(f"{tabela:28} {carregado:>12,} linhas  {time.time() - t0:6.0f} s  {status}")
    if carregado != esperado:
        sys.exit(f"{tabela}: linhas carregadas diferem do Parquet")
    return carregado


def _fmt(coluna: str, v) -> str:
    """Número no padrão brasileiro (1.234.567,89); ano e códigos sem separador."""
    if isinstance(v, bool) or v is None:
        return {True: "sim", False: "não", None: ""}[v]
    if isinstance(v, (int, Decimal)) and coluna not in ("ano",) and not coluna.startswith(("sk_", "cod_")):
        casas = 0 if v == int(v) else 2
        return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return str(v)


def validar(con):
    """Roda cada consulta de checks.sql e grava o resultado em Markdown."""
    # cada consulta termina com ";" no fim da linha; um ";" dentro de comentário é ignorado
    texto = (VALIDACAO / "checks.sql").read_text(encoding="utf-8")
    blocos = [b.strip() for b in re.split(r";[ 	]*$", texto, flags=re.M)]
    saida = [f"# Validação do Data Warehouse\n\nGerado por `etl/load.py` em {datetime.now():%d/%m/%Y %H:%M}.\n"]
    with con.cursor() as cur:
        for bloco in blocos:
            linhas = bloco.splitlines()
            # o título é o último comentário antes da consulta; o cabeçalho do arquivo não entra
            titulo = next((l[3:].strip() for l in reversed(linhas) if l.startswith("-- ")), None)
            consulta = "\n".join(l for l in linhas if not l.startswith("--")).strip()
            if not consulta:
                continue
            cur.execute(consulta)
            nomes = [d[0] for d in cur.description]
            dados = cur.fetchall()
            saida.append(f"\n## {titulo}\n\n| " + " | ".join(nomes) + " |\n|" + "---|" * len(nomes))
            for r in dados:
                saida.append("| " + " | ".join(_fmt(n, v) for n, v in zip(nomes, r)) + " |")
            print(f"\n{titulo}")
            for r in dados[:15]:
                print("  ", r)
    (VALIDACAO / "resultado.md").write_text("\n".join(saida) + "\n", encoding="utf-8")
    print(f"\nresultado gravado em {VALIDACAO / 'resultado.md'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--validar", action="store_true", help="só roda as validações")
    args = ap.parse_args()
    t0 = time.time()
    if not args.validar:
        criar_banco()
    con = conexao()
    if not args.validar:
        ETL_TMP.mkdir(parents=True, exist_ok=True)
        executar_arquivo(con, DDL / "01_dimensoes.sql")
        executar_arquivo(con, DDL / "02_fatos.sql")
        duck = duckdb.connect()
        total = sum(carregar_tabela(con, duck, t) for t in DIMENSOES + FATOS)
        print(f"{'total':28} {total:>12,} linhas")
        executar_arquivo(con, DDL / "03_chaves_indices.sql")
    validar(con)
    con.close()
    print(f"\nconcluído em {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
