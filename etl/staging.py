"""Etapa 2 do ETL: padronização dos arquivos brutos em Parquet (staging).

Para cada .7z do inventário:
  1. descompacta em fluxo, sem gravar o .txt em disco (extract.FluxoDescompactado);
  2. detecta a codificação (UTF-8 no Novo CAGED, latin1 nos outros) e o separador;
  3. lê o CSV com o pyarrow e, no DuckDB, renomeia as colunas para os nomes
     padronizados (config/layouts.py) e converte os tipos: a vírgula decimal vira
     ponto, "{ñ class}" vira NULL e CBO e CNAE ficam como texto com zeros à esquerda;
  4. grava STAGING/<base>/ano=<ano>/<arquivo>.parquet com compressão zstd;
  5. confere se o .txt e o Parquet têm o mesmo número de linhas e registra em
     logs/staging.csv. Linhas com defeito são descartadas, contadas e anotadas no log.

Pode ser executado de novo: arquivos já convertidos são pulados (--forcar refaz).
Na primeira vez que encontra cada layout, grava 1.000 linhas brutas e as mesmas
linhas padronizadas em data/amostras/.

    python etl/staging.py --base caged --anos 2024
    python etl/staging.py --base rais --anos 2014-2016 --workers 2
    python etl/staging.py                       # tudo
"""
import argparse
import csv
import io
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.csv as pacsv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config.caminhos import AMOSTRAS, ETL_TMP, LOGS, STAGING  # noqa: E402
from config.layouts import ESPECIFICACOES, normalizar  # noqa: E402
from extract import Arquivo, FluxoDescompactado, inventario, sha256  # noqa: E402

CAMPOS_LOG = [
    "data_hora", "base", "ano", "tipo", "arquivo_7z", "bytes_7z", "sha256",
    "membro", "bytes_txt", "encoding", "separador", "layout", "linhas_txt",
    "linhas_parquet", "linhas_invalidas", "exemplo_invalida", "colunas_ausentes",
    "segundos", "status",
]


def _ler_cabecalho(inicio: bytes) -> tuple[str, str, list[str]]:
    bruto = inicio.split(b"\n", 1)[0]
    try:
        linha, enc = bruto.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        linha, enc = bruto.decode("latin-1"), "latin-1"
    linha = linha.rstrip("\r\n")
    sep = ";" if linha.count(";") > linha.count(",") else ","
    nomes, vistos = [], {}
    for c in linha.split(sep):
        n = normalizar(c.strip().strip('"')) or "vazio"
        vistos[n] = vistos.get(n, 0) + 1
        nomes.append(n if vistos[n] == 1 else f"{n}_{vistos[n]}")
    return enc, sep, nomes


def _expressoes(base: str, nomes: list[str]) -> tuple[list[str], list[str]]:
    presentes = set(nomes)
    exprs, ausentes = [], []
    por_nome = {}
    for col, tipo, tam, aliases in ESPECIFICACOES[base]:
        orig = next((a for a in aliases if a in presentes), None)
        if orig is None:
            ausentes.append(col)
            sql_tipo = {"int": "INTEGER", "dec": "DOUBLE"}.get(tipo, "VARCHAR")
            e = f"NULL::{sql_tipo}"
        else:
            c = f'trim("{orig}")'
            if tipo == "int":
                e = f"TRY_CAST({c} AS INTEGER)"
            elif tipo == "dec":
                e = f"TRY_CAST(replace({c}, ',', '.') AS DOUBLE)"
            elif tipo == "cod":
                e = f"CASE WHEN regexp_full_match({c}, '[0-9]+') THEN lpad({c}, {tam}, '0') END"
            else:
                e = f"NULLIF({c}, '')"
        por_nome[col] = e
        exprs.append(f"{e} AS {col}")
    # o Novo CAGED não tem a classe CNAE, então ela vem dos 5 primeiros dígitos da subclasse
    if base == "caged" and "cnae_classe" in ausentes and "cnae_subclasse" not in ausentes:
        i = [x.split(" AS ")[-1] for x in exprs].index("cnae_classe")
        exprs[i] = f"left({por_nome['cnae_subclasse']}, 5) AS cnae_classe"
        ausentes.remove("cnae_classe")
    return exprs, ausentes


def _layout(item: Arquivo, sep: str) -> str:
    if item.base == "caged":
        return "caged_legado" if item.tipo == "EST" else f"caged_novo_{item.tipo.lower()}"
    return "rais_txt" if sep == ";" else "rais_comt"


def _gravar_amostras(con, inicio: bytes, enc: str, layout: str, saida: Path):
    AMOSTRAS.mkdir(parents=True, exist_ok=True)
    bruto = AMOSTRAS / f"{layout}_bruto.csv"
    if bruto.exists():
        return
    linhas = inicio.split(b"\n")[:1001]
    texto = b"\n".join(linhas).decode(enc, errors="replace").replace("\r", "")
    bruto.write_text(texto + "\n", encoding="utf-8")
    con.execute(
        f"COPY (SELECT * FROM read_parquet('{saida.as_posix()}') LIMIT 1000) "
        f"TO '{(AMOSTRAS / f'{layout}_staging.csv').as_posix()}' (HEADER, DELIMITER ';')"
    )


def processar(item: Arquivo, forcar: bool = False, threads: int = 4) -> dict:
    saida = STAGING / item.base / f"ano={item.ano}" / f"{item.nome}.parquet"
    reg = {
        "data_hora": datetime.now().isoformat(timespec="seconds"), "base": item.base,
        "ano": item.ano, "tipo": item.tipo, "arquivo_7z": item.caminho.name,
        "bytes_7z": item.caminho.stat().st_size,
    }
    if saida.exists() and not forcar:
        return reg | {"status": "pulado (já existe)"}

    t0 = time.time()
    tmp = ETL_TMP / f"{item.base}_{item.ano}_{item.nome}"
    try:
        reg["sha256"] = sha256(item.caminho)
        fluxo = FluxoDescompactado(item.caminho)
        enc, sep, nomes = _ler_cabecalho(fluxo.inicio)
        fluxo.converter_latin1 = enc == "latin-1"
        exprs, ausentes = _expressoes(item.base, nomes)
        layout = _layout(item, sep)
        reg |= {"encoding": enc, "separador": sep, "layout": layout,
                "colunas_ausentes": " ".join(ausentes)}

        invalidas = []

        def _linha_invalida(linha):
            invalidas.append(linha.text[:200])
            return "skip"

        leitor = pacsv.open_csv(
            io.BufferedReader(fluxo, 16 << 20),
            read_options=pacsv.ReadOptions(column_names=nomes, skip_rows=1, block_size=32 << 20),
            parse_options=pacsv.ParseOptions(delimiter=sep, quote_char='"',
                                              invalid_row_handler=_linha_invalida),
            convert_options=pacsv.ConvertOptions(column_types={n: pa.string() for n in nomes},
                                                 strings_can_be_null=False),
        )

        saida.parent.mkdir(parents=True, exist_ok=True)
        parcial = saida.with_suffix(".parquet.tmp")
        con = duckdb.connect()
        con.execute(f"SET threads={threads}; SET memory_limit='2GB'; "
                    f"SET temp_directory='{(tmp / 'duckdb').as_posix()}'; SET preserve_insertion_order=false")
        con.register("bruto", leitor)
        con.execute(f"""
            COPY (
              SELECT {item.ano}::SMALLINT AS ano, '{item.tipo}' AS tipo_arquivo,
                     '{item.caminho.name}' AS arquivo_origem,
                     {', '.join(exprs)}
              FROM bruto
            ) TO '{parcial.as_posix()}' (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 1000000)
        """)
        reg["linhas_parquet"] = con.execute(
            f"SELECT count(*) FROM read_parquet('{parcial.as_posix()}')").fetchone()[0]
        reg |= {"membro": fluxo.membros[0], "bytes_txt": fluxo.bytes,
                "linhas_txt": fluxo.linhas_de_dados(), "linhas_invalidas": len(invalidas),
                "exemplo_invalida": invalidas[0] if invalidas else ""}
        os.replace(parcial, saida)
        _gravar_amostras(con, fluxo.inicio, enc, layout, saida)
        con.close()
        reg["status"] = "ok" if reg["linhas_txt"] == reg["linhas_parquet"] else "DIVERGENTE"
    except Exception as e:  # registra e segue para o próximo arquivo
        # a causa do erro fica na última linha, por exemplo "LZMAError: Corrupt input data"
        ultima = (str(e).strip().splitlines() or [""])[-1]
        reg["status"] = f"ERRO: {type(e).__name__}: {ultima}"[:300]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    reg["segundos"] = round(time.time() - t0, 1)
    return reg


def _anos(texto: str | None):
    if not texto:
        return None
    anos = set()
    for parte in texto.split(","):
        a, _, b = parte.partition("-")
        anos |= set(range(int(a), int(b or a) + 1))
    return anos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", choices=["caged", "rais"], action="append",
                    help="caged, rais ou ambas (padrão: ambas)")
    ap.add_argument("--anos", help="ex.: 2024 ou 2014-2016 ou 2014,2020")
    ap.add_argument("--tipos", help="filtra tipos de arquivo, ex.: MOV,EST")
    ap.add_argument("--workers", type=int, default=2, help="arquivos em paralelo (padrão 2)")
    ap.add_argument("--limite", type=int, help="processa só os N primeiros (teste)")
    ap.add_argument("--forcar", action="store_true", help="refaz arquivos já convertidos")
    args = ap.parse_args()

    itens = inventario(tuple(args.base or ("caged", "rais")), _anos(args.anos))
    if args.tipos:
        itens = [i for i in itens if i.tipo in args.tipos.upper().split(",")]
    # começa pelos maiores para os workers não ficarem parados no fim
    itens.sort(key=lambda i: -i.caminho.stat().st_size)
    if args.limite:
        itens = itens[: args.limite]
    threads = max(2, (os.cpu_count() or 4) // max(1, args.workers))
    print(f"{len(itens)} arquivos · {args.workers} em paralelo · staging em {STAGING}")

    LOGS.mkdir(exist_ok=True)
    log = LOGS / "staging.csv"
    novo = not log.exists()
    erros = 0
    with open(log, "a", newline="", encoding="utf-8") as f, \
            ProcessPoolExecutor(max_workers=args.workers) as pool:
        w = csv.DictWriter(f, fieldnames=CAMPOS_LOG)
        if novo:
            w.writeheader()
        futuros = {pool.submit(processar, i, args.forcar, threads): i for i in itens}
        for n, fut in enumerate(as_completed(futuros), 1):
            reg = fut.result()
            w.writerow(reg)
            f.flush()
            if reg["status"] not in ("ok", "pulado (já existe)"):
                erros += 1
            print(f"[{n}/{len(itens)}] {reg['base']} {reg['ano']} {reg['arquivo_7z']:32} "
                  f"{reg.get('linhas_parquet', ''):>12} linhas  {reg.get('segundos', ''):>7}s  {reg['status']}",
                  flush=True)
    print(f"fim: {len(itens) - erros} ok/pulados, {erros} com problema. Log em {log}")
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
