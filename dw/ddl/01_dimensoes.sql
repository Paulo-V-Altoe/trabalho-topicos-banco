-- Data Warehouse do mercado de trabalho formal, 2015 a 2024.
-- Dimensões do esquema estrela. Rodado pelo etl/load.py, que apaga e recria o
-- esquema dw a cada carga.
-- Em todas as dimensões a chave -1 é "Não informado".

DROP SCHEMA IF EXISTS dw CASCADE;
CREATE SCHEMA dw;

-- Tempo: um registro por mês. Fatos anuais (RAIS, população) usam o mês 12.
CREATE TABLE dw.dim_tempo (
    sk_tempo                 INTEGER PRIMARY KEY,      -- AAAAMM
    data                     DATE NOT NULL,
    ano                      SMALLINT NOT NULL,
    semestre                 SMALLINT NOT NULL,
    trimestre                SMALLINT NOT NULL,
    mes                      SMALLINT NOT NULL,
    nome_mes                 TEXT NOT NULL,
    mes_ano                  TEXT NOT NULL,
    ipca_indice              DOUBLE PRECISION NOT NULL, -- dez/2013 = 100
    fator_real_dez2024       DOUBLE PRECISION NOT NULL, -- multiplicar pelo valor do mês dá R$ de dez/2024
    metodologia_caged        TEXT NOT NULL,             -- quebra de série em 2020
    pos_reforma_trabalhista  BOOLEAN NOT NULL,          -- a partir de nov/2017
    periodo_pandemia         BOOLEAN NOT NULL           -- mar/2020 a dez/2021
);

-- Geografia: UF (usada pelas fatos agregadas por UF) e município.
CREATE TABLE dw.dim_uf (
    sk_uf       INTEGER PRIMARY KEY,                    -- código IBGE da UF
    sigla_uf    TEXT NOT NULL,
    nome_uf     TEXT NOT NULL,
    cod_regiao  INTEGER NOT NULL,
    regiao      TEXT NOT NULL
);

CREATE TABLE dw.dim_localidade (
    sk_localidade  INTEGER PRIMARY KEY,                 -- código IBGE de 7 dígitos
    cod_ibge7      INTEGER NOT NULL,
    cod_ibge6      INTEGER NOT NULL,                    -- código usado pelo MTE
    municipio      TEXT NOT NULL,
    sk_uf          INTEGER NOT NULL REFERENCES dw.dim_uf,
    sigla_uf       TEXT NOT NULL,
    nome_uf        TEXT NOT NULL,
    regiao         TEXT NOT NULL,
    municipio_uf   TEXT NOT NULL                        -- "Vitória (ES)", para mapas
);

-- Atividade econômica (CNAE 2.0): seção > divisão > grupo > classe.
CREATE TABLE dw.dim_secao (
    sk_secao   INTEGER PRIMARY KEY,                     -- A=1 até U=21
    cod_secao  TEXT NOT NULL,
    secao      TEXT NOT NULL
);

CREATE TABLE dw.dim_atividade (
    sk_atividade  INTEGER PRIMARY KEY,                  -- classe CNAE (5 dígitos)
    cod_classe    TEXT NOT NULL,
    classe        TEXT NOT NULL,
    cod_grupo     TEXT NOT NULL,
    grupo         TEXT NOT NULL,
    cod_divisao   TEXT NOT NULL,
    divisao       TEXT NOT NULL,
    sk_secao      INTEGER NOT NULL REFERENCES dw.dim_secao,
    cod_secao     TEXT NOT NULL,
    secao         TEXT NOT NULL
);

-- Ocupação (CBO 2002) no nível de família: grande grupo > subgrupo principal > família.
CREATE TABLE dw.dim_ocupacao (
    sk_ocupacao             INTEGER PRIMARY KEY,        -- família CBO (4 dígitos)
    cod_familia             TEXT NOT NULL,
    familia                 TEXT NOT NULL,
    ocupacao_exemplo        TEXT NOT NULL,
    qtd_ocupacoes           INTEGER NOT NULL,
    cod_subgrupo_principal  TEXT NOT NULL,
    cod_grande_grupo        INTEGER NOT NULL,
    grande_grupo            TEXT NOT NULL
);

-- Perfil do trabalhador: dimensão junk com todas as combinações.
CREATE TABLE dw.dim_perfil (
    sk_perfil         INTEGER PRIMARY KEY,
    cod_sexo          INTEGER NOT NULL,
    sexo              TEXT NOT NULL,
    cod_faixa_etaria  INTEGER NOT NULL,
    faixa_etaria      TEXT NOT NULL,
    cod_raca_cor      INTEGER NOT NULL,
    raca_cor          TEXT NOT NULL,
    cod_escolaridade  INTEGER NOT NULL,
    escolaridade      TEXT NOT NULL
);

-- Tipo de movimentação do CAGED, harmonizado entre o legado e o Novo CAGED.
CREATE TABLE dw.dim_tipo_mov (
    sk_tipo_mov        INTEGER PRIMARY KEY,
    grupo              TEXT NOT NULL,                   -- Admissão / Desligamento
    tipo_movimentacao  TEXT NOT NULL,
    cod_caged_legado   INTEGER,
    cod_novo_caged     INTEGER
);

-- Porte do estabelecimento (faixa de empregados).
CREATE TABLE dw.dim_porte (
    sk_porte  INTEGER PRIMARY KEY,
    porte     TEXT NOT NULL
);
