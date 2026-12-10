"""Caminhos usados pelo ETL.

Os dados brutos do CAGED e da RAIS são grandes demais para ficar no repositório,
então cada um informa onde eles estão na própria máquina: por variável de ambiente
ou pelo arquivo etl/config/local.env, com linhas no formato CHAVE=caminho.
Se nada for informado, são usadas as pastas padrão.

DADOS_BRUTOS: pasta com as subpastas caged/ e rais/ (ou raid/). Padrão: data/raw
STAGING: Parquet padronizado, cerca de 20 GB. Padrão: data/staging
ETL_TMP: pasta temporária do DuckDB. Padrão: pasta temporária do sistema
DW_PARQUET: dimensões e fatos prontas para a carga. Padrão: pasta dw ao lado do STAGING
"""
import os
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
_LOCAL_ENV = Path(__file__).with_name("local.env")


def _ler_local_env() -> dict:
    valores = {}
    if _LOCAL_ENV.exists():
        for linha in _LOCAL_ENV.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if linha and not linha.startswith("#") and "=" in linha:
                chave, valor = linha.split("=", 1)
                valores[chave.strip()] = valor.strip().strip('"')
    return valores


_ENV = _ler_local_env()


def _caminho(chave: str, padrao: Path) -> Path:
    return Path(os.environ.get(chave) or _ENV.get(chave) or padrao)


DADOS_BRUTOS = _caminho("DADOS_BRUTOS", RAIZ / "data" / "raw")
DIR_CAGED = DADOS_BRUTOS / "caged"
DIR_RAIS = next(
    (DADOS_BRUTOS / n for n in ("rais", "raid") if (DADOS_BRUTOS / n).exists()),
    DADOS_BRUTOS / "rais",
)

STAGING = _caminho("STAGING", RAIZ / "data" / "staging")
ETL_TMP = _caminho("ETL_TMP", Path(tempfile.gettempdir()) / "mercado-trabalho-bi")
# saída do transform.py, lida pelo load.py
DW_PARQUET = _caminho("DW_PARQUET", STAGING.parent / "dw")
REFERENCIA = RAIZ / "data" / "referencia"
AMOSTRAS = RAIZ / "data" / "amostras"
LOGS = RAIZ / "logs"

if __name__ == "__main__":
    for nome in ("DADOS_BRUTOS", "DIR_CAGED", "DIR_RAIS", "STAGING", "ETL_TMP", "DW_PARQUET"):
        caminho = globals()[nome]
        print(f"{nome:13} {caminho}  {'ok' if caminho.exists() else 'NÃO ENCONTRADO'}")
