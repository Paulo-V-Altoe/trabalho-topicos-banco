# Mercado de trabalho formal no Brasil, 2015–2024: ETL e Data Warehouse

Trabalho prático da disciplina COM11075 – Tópicos Especiais em Banco de Dados II (UFES/CCENS, Departamento de Computação).

## Objetivo

Construir a base de uma solução de Business Intelligence sobre os registros administrativos do emprego formal brasileiro: extrair os microdados do CAGED e da RAIS, integrá-los à população do IBGE e ao IPCA do Banco Central, tratá-los e carregá-los num Data Warehouse em esquema estrela. O DW responde como a criação de vagas, os salários reais, a desigualdade e a rotatividade evoluíram entre 2015 e 2024, período que inclui a recessão de 2015–16, a reforma trabalhista de 2017 e a pandemia de 2020.

## Bases de dados

| Base | Fonte | Período | Volume | Formato |
|---|---|---|---|---|
| Novo CAGED: movimentações (MOV, FOR, EXC) | MTE / PDET | 2020–2024 | ≈ 4 milhões de linhas por mês, 28 colunas | txt `;` em .7z, mensal |
| CAGED legado (CAGEDEST) | MTE / PDET | 2015–2019 | ≈ 3–4 milhões de linhas por mês | txt `;` em .7z, mensal |
| RAIS vínculos | MTE / PDET | 2015–2024 | 723,5 milhões de vínculos, 58–60 colunas | txt `;` ou .COMT em .7z, anual |
| Municípios e população | IBGE (localidades e SIDRA) | 2015–2024 | 5.570 municípios | JSON via API |
| IPCA (série 433) | Banco Central, SGS | 2014–2024 | 132 meses | JSON via API |
| CNAE 2.0 e CBO 2002 | IBGE (CONCLA), MTE | — | 673 classes, 627 famílias | CSV / planilhas de layout |

Ao todo foram 401 arquivos .7z (248 do CAGED, 153 da RAIS): 388 GB de texto e 1,19 bilhão de linhas. Os layouts oficiais estão em [docs/layouts](docs/layouts).

**Período:** 2015–2024. O ano de 2014 foi excluído, com autorização do professor, porque quatro arquivos mensais do CAGED legado de 2014 (março, maio, setembro e dezembro) estão corrompidos na origem. O IPCA começa em 2014 só para servir de base ao deflator.

## Arquitetura

```
Fontes (MTE, IBGE, BCB)
  → extract.py      inventário dos .7z e leitura em fluxo (py7zr)
  → staging.py      Parquet padronizado, comprimido e particionado por ano
  → referencias.py  IPCA, municípios, população, CNAE e CBO
  → transform.py    harmonização, limpeza e agregação no DuckDB → dimensões e fatos em Parquet
  → load.py         carga no PostgreSQL (esquema dw) e validações
  → Power BI        dashboards/ (arquivo do relatório)
```

O trabalho pesado é feito no DuckDB, sobre Parquet; o PostgreSQL recebe só o resultado já agregado.

## Modelo do Data Warehouse

Constelação de fatos: 8 fatos agregadas que compartilham 9 dimensões, num total de 41.457.833 linhas. Os scripts estão em [dw/ddl](dw/ddl).

![Modelo dimensional do Data Warehouse](docs/modelo_dimensional.png)

| Dimensão | Linhas | Hierarquia / atributos |
|---|---:|---|
| `dim_tempo` | 120 | ano > semestre > trimestre > mês; índice IPCA; metodologia do CAGED; flags de reforma e pandemia |
| `dim_uf` | 28 | região > UF |
| `dim_localidade` | 5.572 | região > UF > município (IBGE 7 e 6 dígitos) |
| `dim_secao` | 22 | seção CNAE 2.0 |
| `dim_atividade` | 674 | seção > divisão > grupo > classe CNAE 2.0 |
| `dim_ocupacao` | 628 | grande grupo > subgrupo principal > família CBO 2002 |
| `dim_perfil` | 720 | sexo, faixa etária, raça/cor, escolaridade |
| `dim_tipo_mov` | 17 | admissão / desligamento > tipo, com os códigos legado e novo |
| `dim_porte` | 10 | faixa de empregados do estabelecimento |

| Fato | Linhas | Grão |
|---|---:|---|
| `fato_mov_territorio` | 14.800.622 | mês × município × seção CNAE × tipo de movimentação |
| `fato_mov_setor` | 6.730.414 | mês × UF × classe CNAE × tipo de movimentação |
| `fato_mov_ocupacao` | 5.831.107 | mês × UF × família CBO × tipo de movimentação |
| `fato_mov_perfil` | 4.291.011 | mês × UF × perfil × tipo de movimentação |
| `fato_vinc_territorio` | 8.352.542 | ano × município × classe CNAE × porte |
| `fato_vinc_ocupacao` | 158.656 | ano × UF × família CBO |
| `fato_vinc_perfil` | 1.229.990 | ano × UF × perfil × seção CNAE |
| `fato_populacao` | 55.700 | ano × município |

As fatos guardam só somas e contagens (admissões, desligamentos, saldo, vínculos ativos em 31/12, somas de salário nominal e real, etc.). Médias e taxas são calculadas na ferramenta de BI, para continuarem corretas em qualquer nível de agregação. "Não informado" tem a chave −1 em todas as dimensões.

## KPIs

Saldo de empregos formais, variação do saldo sobre o ano anterior, estoque de vínculos ativos em 31/12, crescimento do estoque, empregos formais por mil habitantes, taxa de rotatividade, salário médio real de admissão, remuneração média real, razão salarial mulheres/homens e negros/brancos, participação feminina nas admissões, % de desligamentos a pedido e % de admissões intermitentes ou parciais.

## Principais transformações

O registro completo, com as contagens de cada etapa, está em [docs/log_transformacoes.md](docs/log_transformacoes.md).

- **Padronização:** cinco layouts de arquivo (CAGED legado, Novo CAGED, RAIS por UF, RAIS por região em txt e em .COMT) são renomeados para um vocabulário único de colunas ([etl/config/layouts.py](etl/config/layouts.py)).
- **Harmonização:** os códigos do CAGED legado e do Novo CAGED de sexo, raça/cor, escolaridade, tipo de movimentação e porte são convertidos para os mesmos códigos ([etl/config/harmonizacao.py](etl/config/harmonizacao.py)). O município passa de 6 para 7 dígitos (IBGE).
- **Novo CAGED:** as declarações fora do prazo (FOR) somam e as exclusões (EXC) subtraem, na competência original.
- **Salário real:** valores deflacionados pelo IPCA para R$ de dezembro de 2024.
- **Valores implausíveis:** salários fora da faixa de 0,3 a 150 salários mínimos saem das médias, mas a linha continua nas contagens. Na RAIS, a remuneração média acima de 5 vezes a de dezembro também sai (erro na origem, concentrado na RAIS 2022).
- **Quebra de série em 2020:** a coluna `metodologia_caged` da dimensão tempo separa o CAGED legado do Novo CAGED.

Exemplos de dados antes e depois da padronização estão em [data/amostras](data/amostras): 1.000 linhas de cada layout, no formato bruto e no staging.

## Validação da carga

O `load.py` roda [dw/validacao/checks.sql](dw/validacao/checks.sql) e grava o resultado em [dw/validacao/resultado.md](dw/validacao/resultado.md):

- o número de linhas no Parquet é igual ao do PostgreSQL, em todas as tabelas;
- as 4 fatos do CAGED somam o mesmo saldo (5.614.366) e as 3 da RAIS o mesmo estoque (495.124.771);
- todos os anos de 2015 a 2024 têm os 12 meses do CAGED, a RAIS e a população;
- as chaves estrangeiras garantem que não há chave órfã;
- o estoque da RAIS confere com o número oficial de 2015 a 2022, e o saldo do Novo CAGED de 2024 (+1.693.673) é idêntico ao oficial.

Os arquivos do CAGED legado só têm as declarações entregues no prazo. Por isso, o saldo de 2015–2019 no DW é a série **sem ajustes** (2019: +559.626), e não a série com ajustes mais citada (+644.079).

## Dificuldades encontradas e soluções adotadas

| Dificuldade | Solução |
|---|---|
| Descompactar os .7z em disco deixava a extração em 5 MB/s e enchia o SSD | Leitura em fluxo (`FluxoDescompactado`): 50 MB/s, sem arquivo temporário |
| 388 GB de texto, mais que a memória e o espaço livre | Parquet zstd particionado por ano (16 GB) e DuckDB lendo direto do Parquet |
| Cinco layouts diferentes ao longo dos anos | Dicionário de colunas por layout, com conferência de colunas ausentes por arquivo |
| O grão do registro daria cerca de 740 milhões de linhas no DW | Constelação de 8 fatos agregadas: 41,5 milhões de linhas |
| Remuneração média inflada na RAIS 2022 | Regra da razão média/dezembro maior que 5 |
| Carga lenta com as chaves já criadas | `COPY` primeiro; chaves e índices depois |
| Execução longa | Etapas independentes: o staging pula arquivos já convertidos (`--forcar` refaz) e o transform aceita `--so` |

## Tecnologias

Python 3.12+ (DuckDB, PyArrow, pandas, py7zr, psycopg2), PostgreSQL 16+ (testado no 18), Power BI Desktop, Git/GitHub.

## Estrutura das pastas

| Pasta | Conteúdo |
|---|---|
| `data/raw/` | Arquivos originais (.7z). Fora do Git por causa do tamanho |
| `data/staging/` | Dados padronizados em Parquet. Fora do Git |
| `data/referencia/` | Tabelas de apoio: CNAE, CBO, municípios, população, IPCA |
| `data/amostras/` | Amostras de 1.000 linhas de cada layout, antes e depois da padronização |
| `docs/` | Enunciado, layouts oficiais e log das transformações |
| `etl/` | Scripts de extração, staging, referências, transformação e carga |
| `etl/config/` | Caminhos, layouts e regras de harmonização |
| `dw/ddl/` | Criação das dimensões, das fatos e das chaves |
| `dw/validacao/` | Consultas de validação e o resultado da última carga |
| `dashboards/` | Relatório do Power BI |

## Como executar

1. Instale as dependências:
   ```
   pip install -r requirements.txt
   ```
2. Baixe os microdados do CAGED e da RAIS no PDET/MTE e organize-os numa pasta com as subpastas `caged/` e `rais/`.
3. Copie `etl/config/local.env.exemplo` para `etl/config/local.env` e informe:
   - `DADOS_BRUTOS`: a pasta do passo 2;
   - `STAGING`: onde gravar o Parquet padronizado (cerca de 16 GB). Prefira uma pasta fora de serviços de sincronização, como o OneDrive;
   - `ETL_TMP`: pasta temporária;
   - `PG_HOST`, `PG_PORT`, `PG_DB`, `PG_USER` e `PG_PASSWORD`: o PostgreSQL do DW.
4. Confira o inventário dos arquivos:
   ```
   python etl/extract.py
   ```
5. Padronize os arquivos brutos em Parquet (cerca de 1 h). Arquivos já convertidos são pulados; use `--forcar` para refazer. O resultado de cada arquivo (hash, linhas lidas e gravadas) fica em `logs/staging.csv`.
   ```
   python etl/staging.py --workers 3
   python etl/staging.py --base caged --anos 2024    # só uma parte
   ```
6. Baixe as tabelas de referência:
   ```
   python etl/referencias.py
   ```
7. Transforme o staging no esquema estrela (cerca de 11 min). Dimensões e fatos vão para Parquet em `DW_PARQUET` (padrão `C:/dados-bi/dw`), e o log para `docs/log_transformacoes.md`:
   ```
   python etl/transform.py
   python etl/transform.py --so caged   # só uma parte: dims, caged, rais ou pop
   ```
8. Carregue no PostgreSQL (cerca de 11 min). O script cria o banco se ele não existir, recria o esquema `dw`, carrega as tabelas com `COPY`, cria chaves e índices e roda as validações:
   ```
   python etl/load.py
   python etl/load.py --validar         # só as validações
   ```

Cada etapa pode ser executada de novo sem efeitos colaterais: o staging pula o que já existe e a carga recria o esquema `dw` do zero.

## Dashboards

O relatório do Power BI está em [dashboards](dashboards) como modelo (`.pbit`): ele traz as páginas, os visuais e as medidas, sem os dados. Ao abrir, o Power BI pede a conexão com o PostgreSQL (servidor e banco do `local.env`) e carrega os dados do DW.
