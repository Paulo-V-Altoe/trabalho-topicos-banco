"""Tabelas de referência. São pequenas e ficam versionadas em data/referencia/.

    python etl/referencias.py            baixa só o que falta
    python etl/referencias.py --forcar   baixa tudo de novo

Baixadas por API:
  ipca.csv: BCB SGS série 433 (variação mensal), com o índice acumulado e o
      fator para levar valores a reais de dez/2024
  municipios.csv: IBGE localidades, com código de 7 e de 6 dígitos, nome, UF e região
  populacao.csv: IBGE SIDRA 6579 (estimativas) e 4709 (Censo 2022). Como 2023 não
      tem estimativa oficial, o valor é interpolado entre 2022 e 2024
  cnae.csv: API CNAE 2.0 do IBGE, com classe, grupo, divisão e seção
Lida das planilhas de layout do MTE (docs/layouts):
  cbo.csv: código CBO 2002 de 6 dígitos e nome da ocupação
"""
import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config.caminhos import RAIZ, REFERENCIA  # noqa: E402

ANO_INI, ANO_FIM = 2014, 2024
LAYOUTS = RAIZ / "docs" / "layouts"


def _json(url: str, tentativas: int = 4):
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if i == tentativas - 1:
                raise
            time.sleep(3 * (i + 1))


def ipca() -> pd.DataFrame:
    url = ("https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados?formato=json"
           f"&dataInicial=01/01/{ANO_INI}&dataFinal=31/12/{ANO_FIM}")
    df = pd.DataFrame(_json(url))
    df["data"] = pd.to_datetime(df["data"], format="%d/%m/%Y")
    df["competencia"] = df["data"].dt.year * 100 + df["data"].dt.month
    df["variacao_pct"] = df["valor"].astype(float)
    df["indice"] = (1 + df["variacao_pct"] / 100).cumprod() * 100  # dez/2013 = 100
    df["fator_real_dez2024"] = df["indice"].iloc[-1] / df["indice"]
    assert len(df) == 12 * (ANO_FIM - ANO_INI + 1), "IPCA com meses faltando"
    return df[["competencia", "variacao_pct", "indice", "fator_real_dez2024"]]


def municipios() -> pd.DataFrame:
    linhas = []
    for m in _json("https://servicodados.ibge.gov.br/api/v1/localidades/municipios"):
        uf = (m.get("microrregiao") or {}).get("mesorregiao", {}).get("UF") \
            or m["regiao-imediata"]["regiao-intermediaria"]["UF"]
        linhas.append({
            "cod_ibge7": m["id"], "cod_ibge6": m["id"] // 10, "municipio": m["nome"],
            "cod_uf": uf["id"], "uf": uf["sigla"], "nome_uf": uf["nome"],
            "cod_regiao": uf["regiao"]["id"], "regiao": uf["regiao"]["nome"],
        })
    df = pd.DataFrame(linhas).sort_values("cod_ibge7")
    assert df["cod_ibge6"].is_unique
    return df


def _sidra(tabela: int, variavel: int, ano: int) -> pd.DataFrame:
    url = f"https://apisidra.ibge.gov.br/values/t/{tabela}/n6/all/v/{variavel}/p/{ano}"
    d = _json(url)[1:]
    return pd.DataFrame({"cod_ibge7": [int(x["D1C"]) for x in d],
                         "populacao": pd.to_numeric([x["V"] for x in d], errors="coerce")})


def populacao() -> pd.DataFrame:
    partes = []
    for ano in range(ANO_INI, ANO_FIM + 1):
        if ano == 2022:
            df, fonte = _sidra(4709, 93, 2022), "Censo 2022 (SIDRA 4709)"
        elif ano == 2023:
            continue
        else:
            df, fonte = _sidra(6579, 9324, ano), "Estimativa (SIDRA 6579)"
        partes.append(df.assign(ano=ano, fonte=fonte))
    pop = pd.concat(partes)
    p22 = pop[pop.ano == 2022].set_index("cod_ibge7")["populacao"]
    p24 = pop[pop.ano == 2024].set_index("cod_ibge7")["populacao"]
    p23 = ((p22 + p24) / 2).round().dropna().rename("populacao").reset_index()
    pop = pd.concat([pop, p23.assign(ano=2023, fonte="Interpolação linear 2022–2024")])
    pop["populacao"] = pop["populacao"].astype("Int64")
    return pop[["ano", "cod_ibge7", "populacao", "fonte"]].sort_values(["ano", "cod_ibge7"])


def cnae() -> pd.DataFrame:
    linhas = []
    for c in _json("https://servicodados.ibge.gov.br/api/v2/cnae/classes"):
        g = c["grupo"]; d = g["divisao"]; s = d["secao"]
        linhas.append({
            "cnae_classe": c["id"], "classe": c["descricao"].capitalize(),
            "cnae_grupo": g["id"], "grupo": g["descricao"].capitalize(),
            "cnae_divisao": d["id"], "divisao": d["descricao"].capitalize(),
            "cnae_secao": s["id"], "secao": s["descricao"].capitalize(),
        })
    return pd.DataFrame(linhas).sort_values("cnae_classe")


def cbo() -> pd.DataFrame:
    """Junta as listas de CBO das planilhas do Novo CAGED (mais recente) e da RAIS."""
    novo = pd.read_excel(LAYOUTS / "Layout Não-identificado Novo Caged Movimentação.xlsx",
                         sheet_name="cbo2002ocupação", dtype=str)
    novo.columns = ["cbo", "ocupacao"]
    rais = pd.read_excel(LAYOUTS / "RAIS_vinculos_layout2020.xlsx", sheet_name="ocupação",
                         dtype=str).iloc[:, 0].str.split(":", n=1, expand=True)
    rais.columns = ["cbo", "ocupacao"]
    df = pd.concat([novo, rais]).dropna()
    df["cbo"] = df["cbo"].str.strip().str.zfill(6)
    df["ocupacao"] = df["ocupacao"].str.strip()
    df = df[df["cbo"].str.fullmatch(r"\d{6}")].drop_duplicates("cbo")
    df["cbo_familia"] = df["cbo"].str[:4]
    df["cbo_subgrupo_principal"] = df["cbo"].str[:2]
    df["cbo_grande_grupo"] = df["cbo"].str[:1]
    return df.sort_values("cbo")


TABELAS = {"ipca": ipca, "municipios": municipios, "populacao": populacao, "cnae": cnae, "cbo": cbo}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--forcar", action="store_true")
    args = ap.parse_args()
    REFERENCIA.mkdir(parents=True, exist_ok=True)
    for nome, func in TABELAS.items():
        arq = REFERENCIA / f"{nome}.csv"
        if arq.exists() and not args.forcar:
            print(f"{nome:11} já existe ({arq.name})")
            continue
        df = func()
        df.to_csv(arq, index=False, encoding="utf-8")
        print(f"{nome:11} {len(df):7,} linhas -> {arq.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
