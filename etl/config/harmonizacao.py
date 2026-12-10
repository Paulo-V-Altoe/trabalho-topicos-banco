"""Regras usadas na transformação: período, salário mínimo e tabelas de-para.

Os códigos foram tirados das planilhas de layout em docs/layouts. O CAGED legado
e a RAIS usam a mesma numeração para sexo, raça/cor, escolaridade e porte, mas o
Novo CAGED usa outra. Cada de-para converte o código de origem para o código do DW.
O código -1 significa "Não informado".
"""

# 2014 ficou de fora porque 4 arquivos do CAGED de 2014 estão corrompidos.
# O professor autorizou usar de 2015 a 2024 (10 anos, o mínimo pedido).
ANO_INI, ANO_FIM = 2015, 2024

# Salário mínimo de cada ano, em reais. Salário abaixo de 0,3 SM ou acima de
# 150 SM não entra nas médias.
SALARIO_MINIMO = {2015: 788, 2016: 880, 2017: 937, 2018: 954, 2019: 998,
                  2020: 1045, 2021: 1100, 2022: 1212, 2023: 1320, 2024: 1412}
SM_MIN, SM_MAX = 0.3, 150
# RAIS: se a remuneração média passar de RAZAO_MEDIA_DEZ vezes a de dezembro, o
# valor sai das médias. Na RAIS 2022 isso pegou 613 mil vínculos ativos (média em
# torno de 7,7 vezes a de dezembro); nos outros anos fica entre 0,04% e 0,07%.
RAZAO_MEDIA_DEZ = 5

# Tipo de movimentação
# (código DW, grupo, descrição, código no CAGED legado, código no Novo CAGED)
TIPO_MOV = [
    (1,  "Admissão", "Primeiro emprego",                1,    10),
    (2,  "Admissão", "Reemprego",                       2,    20),
    (3,  "Admissão", "Contrato por prazo determinado",  25,   25),
    (4,  "Admissão", "Reintegração",                    10,   35),
    (5,  "Admissão", "Transferência (entrada)",         3,    70),
    (6,  "Admissão", "Tipo ignorado",                   None, 97),
    (11, "Desligamento", "Demissão sem justa causa",    4,    31),
    (12, "Desligamento", "Demissão com justa causa",    5,    32),
    (13, "Desligamento", "A pedido",                    6,    40),
    (14, "Desligamento", "Término de contrato",         11,   45),
    (15, "Desligamento", "Término de prazo determinado", 43,  43),
    (16, "Desligamento", "Aposentadoria",               7,    50),
    (17, "Desligamento", "Morte",                       8,    60),
    (18, "Desligamento", "Transferência (saída)",       9,    80),
    (19, "Desligamento", "Acordo empregado e empregador", 90, 90),
    (20, "Desligamento", "Culpa recíproca",             None, 33),
    (21, "Desligamento", "Tipo ignorado",               None, 98),
]

# Perfil do trabalhador
SEXO = {1: "Homem", 2: "Mulher", -1: "Não informado"}
# Legado/RAIS: 1 Masc, 2 Fem. Novo CAGED: 1 Homem, 3 Mulher.
SEXO_LEGADO_RAIS = {1: 1, 2: 2}
SEXO_NOVO = {1: 1, 3: 2}

RACA = {1: "Branca", 2: "Preta", 3: "Parda", 4: "Amarela", 5: "Indígena", -1: "Não informada"}
# Legado/RAIS: 1 Indígena, 2 Branca, 4 Preta, 6 Amarela, 8 Parda, 9 Não ident.
RACA_LEGADO_RAIS = {1: 5, 2: 1, 4: 2, 6: 4, 8: 3}
# Novo CAGED: 1 Branca, 2 Preta, 3 Parda, 4 Amarela, 5 Indígena, 6/9 não informada
RACA_NOVO = {1: 1, 2: 2, 3: 3, 4: 4, 5: 5}

# Escolaridade: as três bases usam códigos de 1 a 11 (e 80 para pós no Novo CAGED).
# Agrupamos em 4 faixas.
ESCOLARIDADE = {1: "Fundamental incompleto", 2: "Fundamental completo",
                3: "Médio completo", 4: "Superior completo ou mais", -1: "Não informada"}
ESCOLARIDADE_DE = {**{c: 1 for c in (1, 2, 3, 4)}, 5: 2, 6: 2, 7: 3, 8: 3,
                   **{c: 4 for c in (9, 10, 11, 80)}}

# Faixa etária: (código, rótulo, idade mínima, idade máxima)
FAIXA_ETARIA = [(1, "Até 17 anos", 10, 17), (2, "18 a 24 anos", 18, 24),
                (3, "25 a 29 anos", 25, 29), (4, "30 a 39 anos", 30, 39),
                (5, "40 a 49 anos", 40, 49), (6, "50 a 64 anos", 50, 64),
                (7, "65 anos ou mais", 65, 100)]

# Porte do estabelecimento
PORTE = {1: "Até 4 empregados", 2: "5 a 9", 3: "10 a 19", 4: "20 a 49", 5: "50 a 99",
         6: "100 a 249", 7: "250 a 499", 8: "500 a 999", 9: "1.000 ou mais",
         -1: "Não informado"}
# CAGED legado: de 1 (até 4 empregados) a 9 (1000 ou mais), igual ao DW
PORTE_LEGADO = {c: c for c in range(1, 10)}
# Novo CAGED e RAIS: 1 é zero empregados, 2 é até 4, 3 é 5 a 9, e assim até 10 (1000 ou mais)
PORTE_NOVO_RAIS = {1: 1, 2: 1, **{c: c - 1 for c in range(3, 11)}}

# RAIS: motivo de desligamento
DESLIG_A_PEDIDO = (20, 21)        # rescisão por iniciativa do empregado
DESLIG_EMPREGADOR = (10, 11)      # rescisão por iniciativa do empregador

# CBO: grandes grupos
CBO_GRANDE_GRUPO = {
    0: "Forças armadas, policiais e bombeiros militares",
    1: "Membros superiores do poder público, dirigentes e gerentes",
    2: "Profissionais das ciências e das artes",
    3: "Técnicos de nível médio",
    4: "Trabalhadores de serviços administrativos",
    5: "Trabalhadores dos serviços, vendedores do comércio",
    6: "Trabalhadores agropecuários, florestais e da pesca",
    7: "Trabalhadores da produção de bens e serviços industriais (7)",
    8: "Trabalhadores da produção de bens e serviços industriais (8)",
    9: "Trabalhadores em serviços de reparação e manutenção",
}


def case_sql(expr: str, de_para: dict, senao: str = "-1") -> str:
    """Monta um CASE do SQL a partir de um dicionário {código de origem: código do DW}."""
    whens = " ".join(f"WHEN {k} THEN {v}" for k, v in de_para.items())
    return f"(CASE {expr} {whens} ELSE {senao} END)"
