# Log das transformações

Gerado por `etl/transform.py` em 06/12/2026 14:45. Período: 2015–2024. Saída: `C:\dados-bi\dw`.

## Dimensões

| Tabela | Linhas |
|---|---:|
| `dim_tempo` | 120 |
| `dim_uf` | 28 |
| `dim_localidade` | 5.572 |
| `dim_secao` | 22 |
| `dim_atividade` | 674 |
| `dim_ocupacao` | 628 |
| `dim_perfil` | 720 |
| `dim_tipo_mov` | 17 |
| `dim_porte` | 10 |

## CAGED: movimentações

- Linhas no staging do CAGED: 390.730.722
- Descartadas por competência fora de 2015–2024 (inclui 2014) ou FOR do Novo CAGED com competência anterior a 2020: 27.679.864
- Harmonização gravada em 25 s
- Linhas harmonizadas: 363.050.858
- Declarações fora do prazo (FOR, somam): 7.544.178 (2,08%); exclusões (EXC, subtraem): 454.594 (0,13%)
- Município sem correspondência no IBGE → -1: 1.111.650 (0,31%)
- Classe CNAE sem correspondência → -1: 586 (0,00%)
- Família CBO sem correspondência → -1: 1.107 (0,00%)
- Tipo de movimentação ignorado: 84.471.066 (23,27%)
- Admissões com salário fora de [0,3; 150] SM. excluídas das médias: 3.134.130 de 184.353.718 (1,70%)

| Fato do CAGED | Linhas |
|---|---:|
| `fato_mov_territorio` | 14.800.622 |
| `fato_mov_setor` | 6.730.414 |
| `fato_mov_ocupacao` | 5.831.107 |
| `fato_mov_perfil` | 4.291.011 |

**Saldo anual (admissões − desligamentos, com FOR e EXC no Novo CAGED):**

| Ano | Admissões | Desligamentos | Saldo |
|---|---:|---:|---:|
| 2015 | 16.861.712 | 18.487.263 | -1.625.551 |
| 2016 | 14.172.042 | 15.543.405 | -1.371.363 |
| 2017 | 14.084.869 | 14.208.298 | -123.429 |
| 2018 | 14.887.209 | 14.466.131 | +421.078 |
| 2019 | 15.712.733 | 15.153.107 | +559.626 |
| 2020 | 15.622.621 | 15.812.769 | -190.148 |
| 2021 | 20.943.991 | 18.162.059 | +2.781.932 |
| 2022 | 22.724.105 | 20.709.681 | +2.014.424 |
| 2023 | 23.301.488 | 21.847.364 | +1.454.124 |
| 2024 | 25.567.248 | 23.873.575 | +1.693.673 |

**Como comparar com os números oficiais do MTE:**

- *2015–2019 (CAGED legado):* os arquivos CAGEDEST trazem só as declarações
  entregues no prazo. O saldo do DW é a série **sem ajustes**, igual à soma dos
  saldos mensais divulgados (2019: +559.626). O saldo anual mais citado
  (2019: +644.079) é a série **com ajustes**, que inclui declarações fora do
  prazo, publicadas em arquivos separados (CAGED Ajustes) que não fazem parte
  desta base.
- *2020–2024 (Novo CAGED):* os arquivos FOR (fora do prazo) e EXC (exclusões)
  já estão incorporados, então o saldo é o **revisado**. Em 2020 o valor
  divulgado na época era +142.690. As declarações atrasadas
  (FOR: −322.302) e as exclusões (EXC: −39.112) levaram a −190.148, e o
  MTE também revisou 2020 para negativo.
- As duas metodologias não são comparáveis diretamente (quebra de série em
  2020). A dimensão tempo traz a coluna `metodologia_caged` para separar os
  períodos no BI.

## RAIS: vínculos

- Harmonização gravada em 109 s
- Vínculos 2015–2024: 723.503.078; ativos em 31/12: 495.124.771
- Município sem correspondência → -1: 21.298 (0,00%)
- Classe CNAE sem correspondência → -1: 12.370 (0,00%)
- Família CBO sem correspondência → -1: 787.822 (0,11%)
- Ativos com remuneração zerada ou fora de [0.3; 150] SM, fora das médias: 22.763.999 (4,60%)
  - dos quais com média > 5× a remuneração de dezembro (erro na origem, concentrado na RAIS 2022): 846.248 (0,17%)
    - 2015: 25.740
    - 2016: 24.088
    - 2017: 24.125
    - 2018: 29.323
    - 2019: 19.519
    - 2020: 21.698
    - 2021: 17.841
    - 2022: 613.337
    - 2023: 32.765
    - 2024: 37.812

| Fato da RAIS | Linhas |
|---|---:|
| `fato_vinc_territorio` | 8.352.542 |
| `fato_vinc_ocupacao` | 158.656 |
| `fato_vinc_perfil` | 1.229.990 |

**Estoque de vínculos ativos em 31/12:**

| Ano | Vínculos ativos | Remuneração média real (R$ dez/2024) |
|---|---:|---:|
| 2015 | 48.060.807 | 4.107,18 |
| 2016 | 46.060.198 | 4.064,62 |
| 2017 | 46.281.590 | 4.137,95 |
| 2018 | 46.631.115 | 4.102,35 |
| 2019 | 46.716.492 | 4.104,19 |
| 2020 | 46.236.176 | 4.018,41 |
| 2021 | 48.728.871 | 3.873,16 |
| 2022 | 52.790.864 | 3.964,39 |
| 2023 | 55.818.007 | 4.032,98 |
| 2024 | 57.800.651 | 4.108,70 |

## IBGE: população

| Tabela | Linhas |
|---|---:|
| `fato_populacao` | 55.700 |

Tempo total: 11.2 min
