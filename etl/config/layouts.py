"""Nomes padronizados das colunas do staging.

O MTE muda o nome das colunas de um layout para outro. A ocupação, por exemplo,
aparece como "CBO 2002 Ocupação", "CBO Ocupação 2002", "cbo2002ocupação" e
"CBO 2002 Ocupação - Código". Para cada coluna do staging há uma lista de nomes
aceitos, já passados por normalizar() (sem acento, minúsculos, só letras e
números, sem o sufixo "codigo"). Usamos o primeiro nome que existir no arquivo.
Se nenhum existir, a coluna fica nula, como o indicador de trabalho intermitente
nos anos antes da reforma de 2017.

Tipos de conversão:
  int: inteiro; códigos que não são número, como "{ñ class}", viram NULL
  dec: decimal, com vírgula ou ponto
  cod: código guardado como texto sem espaços (CBO, CNAE), completado com
       zeros à esquerda até o tamanho tam
"""
import re
import unicodedata


def normalizar(nome: str) -> str:
    s = unicodedata.normalize("NFKD", nome)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9]", "", s)
    return re.sub(r"codigo$", "", s)


# (coluna no staging, tipo, tamanho para 'cod', nomes aceitos)
CAGED = [
    ("competencia",      "int", None, ["competenciamov", "competenciadeclarada"]),
    ("competencia_dec",  "int", None, ["competenciadec"]),
    ("competencia_exc",  "int", None, ["competenciaexc"]),
    ("uf",               "int", None, ["uf"]),
    ("mun6",             "int", None, ["municipio"]),
    ("cnae_classe",      "cod", 5,    ["cnae20classe"]),
    ("cnae_subclasse",   "cod", 7,    ["subclasse", "cnae20subclas"]),
    ("secao",            "txt", None, ["secao"]),
    ("subsetor_ibge",    "int", None, ["ibgesubsetor"]),
    ("cbo",              "cod", 6,    ["cbo2002ocupacao"]),
    ("admitido_desligado", "int", None, ["admitidosdesligados"]),
    ("tipo_mov",         "int", None, ["tipomovimentacao", "tipomovdesagregado"]),
    ("saldo",            "int", None, ["saldomovimentacao", "saldomov"]),
    ("sexo",             "int", None, ["sexo"]),
    ("idade",            "int", None, ["idade"]),
    ("raca_cor",         "int", None, ["racacor"]),
    ("escolaridade",     "int", None, ["graudeinstrucao", "grauinstrucao"]),
    ("deficiencia",      "int", None, ["tipodedeficiencia", "tipodefic"]),
    ("horas_contrato",   "dec", None, ["horascontratuais", "qtdhoracontrat"]),
    ("salario",          "dec", None, ["salario", "salariomensal"]),
    ("salario_fixo",     "dec", None, ["valorsalariofixo"]),
    ("unidade_salario",  "int", None, ["unidadesalario"]),
    ("tam_estab",        "int", None, ["tamestabjan", "faixaempriniciojan"]),
    ("tipo_estab",       "int", None, ["tipoestabelecimento", "tipoestab"]),
    ("tipo_empregador",  "int", None, ["tipoempregador"]),
    ("categoria",        "int", None, ["categoria"]),
    ("tempo_emprego",    "dec", None, ["tempoemprego"]),
    ("aprendiz",         "int", None, ["indicadoraprendiz", "indaprendiz"]),
    ("intermitente",     "int", None, ["indtrabintermitente"]),
    ("parcial",          "int", None, ["indtrabparcial"]),
    ("fora_prazo",       "int", None, ["indicadordeforadoprazo"]),
    ("origem_informacao", "int", None, ["origemdainformacao"]),
]

RAIS = [
    ("mun6",             "int", None, ["municipio"]),
    ("mun6_trab",        "int", None, ["muntrab", "municipiotrab"]),
    ("cnae_classe",      "cod", 5,    ["cnae20classe"]),
    ("cnae_subclasse",   "cod", 7,    ["cnae20subclasse"]),
    ("subsetor_ibge",    "int", None, ["ibgesubsetor"]),
    ("cbo",              "cod", 6,    ["cboocupacao2002", "cbo2002ocupacao"]),
    ("vinculo_ativo_3112", "int", None, ["vinculoativo3112", "indvinculoativo3112"]),
    ("tipo_vinculo",     "int", None, ["tipovinculo"]),
    ("tipo_admissao",    "int", None, ["tipoadmissao", "tipoadmissaotrabalhador"]),
    ("mes_admissao",     "int", None, ["mesadmissao"]),
    ("mes_desligamento", "int", None, ["mesdesligamento"]),
    ("motivo_desligamento", "int", None, ["motivodesligamento"]),
    ("sexo",             "int", None, ["sexotrabalhador", "sexo"]),
    ("idade",            "int", None, ["idade"]),
    ("raca_cor",         "int", None, ["racacor"]),
    ("escolaridade",     "int", None, ["escolaridadeapos2005"]),
    ("deficiencia",      "int", None, ["indportadordefic"]),
    ("nacionalidade",    "int", None, ["nacionalidade"]),
    ("horas_contrato",   "int", None, ["qtdhoracontr"]),
    ("tempo_emprego",    "dec", None, ["tempoemprego"]),
    ("remun_media_nom",  "dec", None, ["vlremunmedianom", "vlremmedianom"]),
    ("remun_media_sm",   "dec", None, ["vlremunmediasm", "vlremmediasm"]),
    ("remun_dez_nom",    "dec", None, ["vlremundezembronom", "vlremdezembronom"]),
    ("tam_estab",        "int", None, ["tamanhoestabelecimento"]),
    ("natureza_juridica", "int", None, ["naturezajuridica"]),
    ("simples",          "int", None, ["indsimples", "indestabelecimentoparticipantesimples"]),
    ("intermitente",     "int", None, ["indtrabintermitente", "indtrabalhointermitente"]),
    ("parcial",          "int", None, ["indtrabparcial", "indtrabalhoparcial"]),
]

ESPECIFICACOES = {"caged": CAGED, "rais": RAIS}
