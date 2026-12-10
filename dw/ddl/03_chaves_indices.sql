-- Chaves primárias, chaves estrangeiras e índices das fatos.
-- Rodado pelo etl/load.py depois da carga, porque criar índices com a tabela
-- cheia é mais rápido do que atualizá-los a cada linha inserida. Se algum código
-- da fato não existir na dimensão, a chave estrangeira dá erro e a carga para,
-- então não sobra chave órfã.

ALTER TABLE dw.fato_mov_territorio
    ADD PRIMARY KEY (sk_tempo, sk_localidade, sk_secao, sk_tipo_mov),
    ADD FOREIGN KEY (sk_tempo)      REFERENCES dw.dim_tempo,
    ADD FOREIGN KEY (sk_localidade) REFERENCES dw.dim_localidade,
    ADD FOREIGN KEY (sk_secao)      REFERENCES dw.dim_secao,
    ADD FOREIGN KEY (sk_tipo_mov)   REFERENCES dw.dim_tipo_mov;

ALTER TABLE dw.fato_mov_setor
    ADD PRIMARY KEY (sk_tempo, sk_uf, sk_atividade, sk_tipo_mov),
    ADD FOREIGN KEY (sk_tempo)     REFERENCES dw.dim_tempo,
    ADD FOREIGN KEY (sk_uf)        REFERENCES dw.dim_uf,
    ADD FOREIGN KEY (sk_atividade) REFERENCES dw.dim_atividade,
    ADD FOREIGN KEY (sk_tipo_mov)  REFERENCES dw.dim_tipo_mov;

ALTER TABLE dw.fato_mov_ocupacao
    ADD PRIMARY KEY (sk_tempo, sk_uf, sk_ocupacao, sk_tipo_mov),
    ADD FOREIGN KEY (sk_tempo)    REFERENCES dw.dim_tempo,
    ADD FOREIGN KEY (sk_uf)       REFERENCES dw.dim_uf,
    ADD FOREIGN KEY (sk_ocupacao) REFERENCES dw.dim_ocupacao,
    ADD FOREIGN KEY (sk_tipo_mov) REFERENCES dw.dim_tipo_mov;

ALTER TABLE dw.fato_mov_perfil
    ADD PRIMARY KEY (sk_tempo, sk_uf, sk_perfil, sk_tipo_mov),
    ADD FOREIGN KEY (sk_tempo)    REFERENCES dw.dim_tempo,
    ADD FOREIGN KEY (sk_uf)       REFERENCES dw.dim_uf,
    ADD FOREIGN KEY (sk_perfil)   REFERENCES dw.dim_perfil,
    ADD FOREIGN KEY (sk_tipo_mov) REFERENCES dw.dim_tipo_mov;

ALTER TABLE dw.fato_vinc_territorio
    ADD PRIMARY KEY (sk_tempo, sk_localidade, sk_atividade, sk_porte),
    ADD FOREIGN KEY (sk_tempo)      REFERENCES dw.dim_tempo,
    ADD FOREIGN KEY (sk_localidade) REFERENCES dw.dim_localidade,
    ADD FOREIGN KEY (sk_atividade)  REFERENCES dw.dim_atividade,
    ADD FOREIGN KEY (sk_porte)      REFERENCES dw.dim_porte;

ALTER TABLE dw.fato_vinc_ocupacao
    ADD PRIMARY KEY (sk_tempo, sk_uf, sk_ocupacao),
    ADD FOREIGN KEY (sk_tempo)    REFERENCES dw.dim_tempo,
    ADD FOREIGN KEY (sk_uf)       REFERENCES dw.dim_uf,
    ADD FOREIGN KEY (sk_ocupacao) REFERENCES dw.dim_ocupacao;

ALTER TABLE dw.fato_vinc_perfil
    ADD PRIMARY KEY (sk_tempo, sk_uf, sk_perfil, sk_secao),
    ADD FOREIGN KEY (sk_tempo)  REFERENCES dw.dim_tempo,
    ADD FOREIGN KEY (sk_uf)     REFERENCES dw.dim_uf,
    ADD FOREIGN KEY (sk_perfil) REFERENCES dw.dim_perfil,
    ADD FOREIGN KEY (sk_secao)  REFERENCES dw.dim_secao;

ALTER TABLE dw.fato_populacao
    ADD PRIMARY KEY (sk_tempo, sk_localidade),
    ADD FOREIGN KEY (sk_tempo)      REFERENCES dw.dim_tempo,
    ADD FOREIGN KEY (sk_localidade) REFERENCES dw.dim_localidade;

-- A chave primária já indexa sk_tempo (primeira coluna). Índices extras
-- para os filtros mais comuns do BI:
CREATE INDEX ON dw.fato_mov_territorio (sk_localidade);
CREATE INDEX ON dw.fato_vinc_territorio (sk_localidade);
CREATE INDEX ON dw.fato_mov_setor (sk_atividade);

ANALYZE;
