-- Tabelas fato. São criadas sem chaves: o etl/load.py carrega os dados e só
-- depois roda 03_chaves_indices.sql, porque carregar sem índices é mais rápido.
--
-- As medidas são só somas e contagens. Médias e taxas são calculadas no BI
-- (por exemplo, salário médio real = soma_salario_real / qtd_salario_valido),
-- assim continuam certas em qualquer nível de agregação.

-- CAGED: medidas comuns às quatro fatos mensais
--   qtd_movimentacoes, qtd_admissoes, qtd_desligamentos, saldo
--   qtd_salario_valido, soma_salario_nominal, soma_salario_real  (admissões com salário entre 0,3 e 150 SM)
--   qtd_adm_intermitente, qtd_adm_parcial

CREATE TABLE dw.fato_mov_territorio (     -- mês x município x seção CNAE x tipo
    sk_tempo INTEGER, sk_localidade INTEGER, sk_secao INTEGER, sk_tipo_mov INTEGER,
    qtd_movimentacoes BIGINT, qtd_admissoes BIGINT, qtd_desligamentos BIGINT, saldo BIGINT,
    qtd_salario_valido BIGINT, soma_salario_nominal NUMERIC(18,2), soma_salario_real NUMERIC(18,2),
    qtd_adm_intermitente BIGINT, qtd_adm_parcial BIGINT
);

CREATE TABLE dw.fato_mov_setor (          -- mês x UF x classe CNAE x tipo
    sk_tempo INTEGER, sk_uf INTEGER, sk_atividade INTEGER, sk_tipo_mov INTEGER,
    qtd_movimentacoes BIGINT, qtd_admissoes BIGINT, qtd_desligamentos BIGINT, saldo BIGINT,
    qtd_salario_valido BIGINT, soma_salario_nominal NUMERIC(18,2), soma_salario_real NUMERIC(18,2),
    qtd_adm_intermitente BIGINT, qtd_adm_parcial BIGINT
);

CREATE TABLE dw.fato_mov_ocupacao (       -- mês x UF x família CBO x tipo
    sk_tempo INTEGER, sk_uf INTEGER, sk_ocupacao INTEGER, sk_tipo_mov INTEGER,
    qtd_movimentacoes BIGINT, qtd_admissoes BIGINT, qtd_desligamentos BIGINT, saldo BIGINT,
    qtd_salario_valido BIGINT, soma_salario_nominal NUMERIC(18,2), soma_salario_real NUMERIC(18,2),
    qtd_adm_intermitente BIGINT, qtd_adm_parcial BIGINT
);

CREATE TABLE dw.fato_mov_perfil (         -- mês x UF x perfil x tipo
    sk_tempo INTEGER, sk_uf INTEGER, sk_perfil INTEGER, sk_tipo_mov INTEGER,
    qtd_movimentacoes BIGINT, qtd_admissoes BIGINT, qtd_desligamentos BIGINT, saldo BIGINT,
    qtd_salario_valido BIGINT, soma_salario_nominal NUMERIC(18,2), soma_salario_real NUMERIC(18,2),
    qtd_adm_intermitente BIGINT, qtd_adm_parcial BIGINT
);

-- RAIS: medidas comuns às três fatos anuais (sk_tempo = AAAA12)
--   qtd_vinculos (todos os vínculos do ano), qtd_ativos_3112 (estoque)
--   qtd_remun_valida, soma_remun_nominal, soma_remun_real  (ativos com remuneração entre 0,3 e 150 SM)
--   soma_tempo_emprego_ativos (meses), qtd_admitidos_ano, qtd_desligados,
--   qtd_deslig_a_pedido, qtd_deslig_empregador, qtd_ativos_intermitente, qtd_ativos_parcial

CREATE TABLE dw.fato_vinc_territorio (    -- ano x município x classe CNAE x porte
    sk_tempo INTEGER, sk_localidade INTEGER, sk_atividade INTEGER, sk_porte INTEGER,
    qtd_vinculos BIGINT, qtd_ativos_3112 BIGINT, qtd_remun_valida BIGINT,
    soma_remun_nominal NUMERIC(18,2), soma_remun_real NUMERIC(18,2), soma_tempo_emprego_ativos NUMERIC(18,1),
    qtd_admitidos_ano BIGINT, qtd_desligados BIGINT, qtd_deslig_a_pedido BIGINT, qtd_deslig_empregador BIGINT,
    qtd_ativos_intermitente BIGINT, qtd_ativos_parcial BIGINT
);

CREATE TABLE dw.fato_vinc_ocupacao (      -- ano x UF x família CBO
    sk_tempo INTEGER, sk_uf INTEGER, sk_ocupacao INTEGER,
    qtd_vinculos BIGINT, qtd_ativos_3112 BIGINT, qtd_remun_valida BIGINT,
    soma_remun_nominal NUMERIC(18,2), soma_remun_real NUMERIC(18,2), soma_tempo_emprego_ativos NUMERIC(18,1),
    qtd_admitidos_ano BIGINT, qtd_desligados BIGINT, qtd_deslig_a_pedido BIGINT, qtd_deslig_empregador BIGINT,
    qtd_ativos_intermitente BIGINT, qtd_ativos_parcial BIGINT
);

CREATE TABLE dw.fato_vinc_perfil (        -- ano x UF x perfil x seção CNAE
    sk_tempo INTEGER, sk_uf INTEGER, sk_perfil INTEGER, sk_secao INTEGER,
    qtd_vinculos BIGINT, qtd_ativos_3112 BIGINT, qtd_remun_valida BIGINT,
    soma_remun_nominal NUMERIC(18,2), soma_remun_real NUMERIC(18,2), soma_tempo_emprego_ativos NUMERIC(18,1),
    qtd_admitidos_ano BIGINT, qtd_desligados BIGINT, qtd_deslig_a_pedido BIGINT, qtd_deslig_empregador BIGINT,
    qtd_ativos_intermitente BIGINT, qtd_ativos_parcial BIGINT
);

-- IBGE: população (para empregos por mil habitantes)
CREATE TABLE dw.fato_populacao (          -- ano x município
    sk_tempo INTEGER, sk_localidade INTEGER, populacao BIGINT, fonte TEXT
);
