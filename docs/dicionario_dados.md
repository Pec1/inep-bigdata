# Dicionário de dados — base tratada

`dados/processados/escolas_ativas_2024.parquet` — **181.065 escolas ativas × 49 colunas**, uma linha por escola (chave `CO_ENTIDADE`, sem duplicados). Gerada por `src/02_tratamento.py`.

Os nomes em MAIÚSCULAS com prefixo `IN_`, `QT_`, `TP_`, `CO_`, `NO_`, `DT_` vêm do INEP (ver o dicionário oficial dentro do `.zip`). As demais foram criadas no tratamento.

## Identificação

| Coluna | Tipo | Descrição |
|---|---|---|
| `CO_ENTIDADE` | texto | Código INEP da escola (chave das duas bases) |
| `NO_ENTIDADE` | texto | Nome da escola |
| `CO_REGIAO`, `NO_REGIAO` | int / texto | Região (1 Norte · 2 Nordeste · 3 Sudeste · 4 Sul · 5 Centro-Oeste) |
| `CO_UF`, `SG_UF` | int / texto | Código IBGE e sigla da UF |
| `CO_MUNICIPIO`, `NO_MUNICIPIO` | int / texto | Código IBGE (7 dígitos) e nome do município |
| `TP_DEPENDENCIA`, `REDE` | int / texto | 1 Federal · 2 Estadual · 3 Municipal · 4 Privada |
| `TP_LOCALIZACAO`, `LOCALIZACAO` | int / texto | 1 Urbana · 2 Rural |
| `DT_ANO_LETIVO_INICIO`, `DT_ANO_LETIVO_TERMINO` | data | Convertidas do formato SAS (`12FEB2024:00:00:00`) |
| `DURACAO_ANO_LETIVO_DIAS` | int | Término − início, em dias corridos (só descritiva) |

## Itens de infraestrutura (0 = não tem · 1 = tem)

| Coluna | Dimensão | Origem |
|---|---|---|
| `IN_AGUA_POTAVEL` | Básica | INEP |
| `ENERGIA_DISPONIVEL` | Básica | **Criada**: 1 − `IN_ENERGIA_INEXISTENTE` |
| `ESGOTO_ADEQUADO` | Básica | **Criada**: `IN_ESGOTO_REDE_PUBLICA` ou `IN_ESGOTO_FOSSA_SEPTICA` (critério de saneamento adequado do IBGE) |
| `IN_BANHEIRO` | Básica | INEP |
| `LIXO_ADEQUADO` | Básica | **Criada**: `IN_LIXO_SERVICO_COLETA` ou `IN_LIXO_DESTINO_FINAL_PUBLICO` |
| `IN_BIBLIOTECA_SALA_LEITURA` | Pedagógica | INEP |
| `IN_LABORATORIO_CIENCIAS` | Pedagógica | INEP |
| `IN_LABORATORIO_INFORMATICA` | Pedagógica | INEP |
| `IN_QUADRA_ESPORTES` | Pedagógica | INEP |
| `IN_REFEITORIO` | Pedagógica | INEP |
| `IN_INTERNET` | Digital | INEP |
| `IN_INTERNET_ALUNOS` | Digital | INEP |
| `IN_BANDA_LARGA` | Digital | INEP; vazio quando não há internet → 0 |
| `EQUIP_ALUNOS` | Digital | **Criada**: 1 se desktop + portátil + tablet para alunos > 0 (vazio em 394 escolas com quantidades sentinela/vazias) |

As colunas-fonte dos itens criados (`IN_ENERGIA_INEXISTENTE`, `IN_ESGOTO_*`, `IN_LIXO_*`) também ficam na base, para conferência.

## Quantidades

| Coluna | Descrição |
|---|---|
| `QT_MAT_BAS` | Matrículas da educação básica (vazio em 1.779 escolas ativas) |
| `QT_DOC_BAS` | Docentes da educação básica |
| `QT_SALAS_UTILIZADAS` | Salas de aula utilizadas |
| `QT_DESKTOP_ALUNO`, `QT_COMP_PORTATIL_ALUNO`, `QT_TABLET_ALUNO` | Equipamentos para alunos (sentinela 88888 → vazio) |
| `EQUIP_POR_ALUNO` | **Criada**: soma dos equipamentos ÷ matrículas; vazio sem matrícula ou acima de 2 (65 casos implausíveis) |

## Índice de Infraestrutura Escolar

| Coluna | Escala | Cálculo |
|---|---|---|
| `DIM_BASICA` | 0–100 | % dos 5 itens básicos que a escola tem |
| `DIM_PEDAGOGICA` | 0–100 | % dos 5 itens pedagógicos |
| `DIM_DIGITAL` | 0–100 | % dos 4 itens digitais |
| `IIE` | 0–100 | Média das três dimensões (pesos iguais) |

Cada dimensão é a média dos itens **informados** pela escola; um item vazio não conta como zero.

## Cursos técnicos (vindos do `suplemento_cursos_tecnicos_2024.csv`)

| Coluna | Descrição |
|---|---|
| `N_CURSOS_TEC` | Nº de cursos técnicos oferecidos pela escola (0 se nenhum) |
| `N_AREAS_TEC` | Nº de eixos/áreas tecnológicas distintas |
| `MAT_CURSO_TEC` | Matrículas em cursos técnicos |
| `OFERTA_TECNICA` | 1 se a escola oferece ao menos um curso técnico (10.199 escolas) |
