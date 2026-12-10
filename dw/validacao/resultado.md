# Validação do Data Warehouse

Gerado por `etl/load.py` em 08/12/2026 20:12.


## Linhas por tabela (contagem exata; deve bater com o Parquet)

| tabela | linhas |
|---|---|
| dim_porte | 10 |
| dim_tipo_mov | 17 |
| dim_secao | 22 |
| dim_uf | 28 |
| dim_tempo | 120 |
| dim_perfil | 720 |
| dim_ocupacao | 628 |
| dim_atividade | 674 |
| dim_localidade | 5.572 |
| fato_populacao | 55.700 |
| fato_vinc_ocupacao | 158.656 |
| fato_vinc_perfil | 1.229.990 |
| fato_mov_perfil | 4.291.011 |
| fato_mov_ocupacao | 5.831.107 |
| fato_mov_territorio | 14.800.622 |
| fato_vinc_territorio | 8.352.542 |
| fato_mov_setor | 6.730.414 |

## Todos os anos de 2015 a 2024 presentes em cada fonte

| ano | meses_caged | tem_rais | municipios_pop |
|---|---|---|---|
| 2015 | 12 | sim | 5.570 |
| 2016 | 12 | sim | 5.570 |
| 2017 | 12 | sim | 5.570 |
| 2018 | 12 | sim | 5.570 |
| 2019 | 12 | sim | 5.570 |
| 2020 | 12 | sim | 5.570 |
| 2021 | 12 | sim | 5.570 |
| 2022 | 12 | sim | 5.570 |
| 2023 | 12 | sim | 5.570 |
| 2024 | 12 | sim | 5.570 |

## Saldo anual do CAGED (compare com o divulgado pelo MTE; no CAGED legado faltam as declarações fora do prazo)

| ano | admissoes | desligamentos | saldo |
|---|---|---|---|
| 2015 | 16.861.712 | 18.487.263 | -1.625.551 |
| 2016 | 14.172.042 | 15.543.405 | -1.371.363 |
| 2017 | 14.084.869 | 14.208.298 | -123.429 |
| 2018 | 14.887.209 | 14.466.131 | 421.078 |
| 2019 | 15.712.733 | 15.153.107 | 559.626 |
| 2020 | 15.622.621 | 15.812.769 | -190.148 |
| 2021 | 20.943.991 | 18.162.059 | 2.781.932 |
| 2022 | 22.724.105 | 20.709.681 | 2.014.424 |
| 2023 | 23.301.488 | 21.847.364 | 1.454.124 |
| 2024 | 25.567.248 | 23.873.575 | 1.693.673 |

## As quatro fatos do CAGED somam o mesmo saldo (consistência entre agregações)

| fato | saldo_total | movimentacoes |
|---|---|---|
| perfil | 5.614.366 | 362.141.670 |
| setor | 5.614.366 | 362.141.670 |
| ocupacao | 5.614.366 | 362.141.670 |
| territorio | 5.614.366 | 362.141.670 |

## As três fatos da RAIS somam o mesmo estoque

| fato | ativos | vinculos |
|---|---|---|
| territorio | 495.124.771 | 723.503.078 |
| ocupacao | 495.124.771 | 723.503.078 |
| perfil | 495.124.771 | 723.503.078 |

## Estoque em 31/12 e remuneração média real por ano (RAIS)

| ano | vinculos_ativos | remun_media_real |
|---|---|---|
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

## Participação de "Não informado" (-1) por dimensão

| dimensao | pct |
|---|---|
| RAIS ocupação | 0,11 |
| CAGED ocupação | 0 |
| CAGED localidade | 0,31 |
| RAIS localidade | 0,00 |
| CAGED atividade | 0 |

## Empregos formais por mil habitantes, por UF, em 2024 (KPI que cruza RAIS e IBGE)

| sigla_uf | vinculos_ativos | populacao | empregos_por_mil_hab |
|---|---|---|---|
| DF | 1.707.305 | 2.982.818 | 572,40 |
| SC | 2.863.776 | 8.058.441 | 355,40 |
| SP | 15.994.587 | 45.973.194 | 347,90 |
| MT | 1.208.925 | 3.836.399 | 315,10 |
| PR | 3.717.135 | 11.824.665 | 314,40 |
| RS | 3.287.525 | 11.229.915 | 292,70 |
| MS | 831.160 | 2.901.895 | 286,40 |
| MG | 6.094.585 | 21.322.691 | 285,80 |
| RJ | 4.744.216 | 17.219.679 | 275,50 |
| ES | 1.101.019 | 4.102.129 | 268,40 |
| GO | 1.950.312 | 7.350.483 | 265,30 |
| TO | 408.312 | 1.577.342 | 258,90 |
| RO | 413.955 | 1.746.227 | 237,10 |
| RR | 148.049 | 716.793 | 206,50 |
| RN | 709.350 | 3.446.071 | 205,80 |
| AC | 180.093 | 880.631 | 204,50 |
| SE | 467.807 | 2.291.077 | 204,20 |
| CE | 1.871.093 | 9.233.656 | 202,60 |
| PE | 1.919.501 | 9.539.029 | 201,20 |
| AL | 636.259 | 3.220.104 | 197,60 |
| PB | 811.007 | 4.145.040 | 195,70 |
| AP | 154.926 | 802.837 | 193 |
| AM | 801.349 | 4.281.209 | 187,20 |
| BA | 2.774.157 | 14.850.513 | 186,80 |
| PI | 568.830 | 3.375.646 | 168,50 |
| PA | 1.445.663 | 8.664.306 | 166,90 |
| MA | 977.685 | 7.010.960 | 139,50 |
