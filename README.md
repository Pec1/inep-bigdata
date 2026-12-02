# Além do Giz — Desigualdade de infraestrutura nas escolas brasileiras (Censo Escolar 2024)

Trabalho da **AV3 de Análises de Negócios com Uso de Big Data** (UNIJORGE).

**Integrantes:** Davi Ribeiro Claros · Gustavo Machado da Silva · Paulo Victor Lima · Thaís Bitencourt Portela

**Vídeo de apresentação:** _[colar aqui o link do vídeo — acesso sem pedir permissão]_

---

## Objetivo

Atuamos como uma equipe de dados de apoio à gestão educacional. A pergunta é:

> **A infraestrutura das escolas brasileiras é desigual? E qual fator mais se associa a essa desigualdade: estar na zona rural, a rede que administra a escola, a região do país ou oferecer curso técnico?**

Para responder, criamos o **Índice de Infraestrutura Escolar (IIE, 0 a 100)** a partir de 14 itens do Censo Escolar, agrupados em três dimensões com o mesmo peso (básica, pedagógica e digital), e testamos quatro hipóteses:

| | Hipótese | Resultado |
|---|---|---|
| H1 | Escolas rurais têm IIE menor que as urbanas, inclusive dentro da mesma rede | **Confirmada**: 47,9 x 73,4; efeito grande nas redes municipal e estadual, pequeno na privada, não vale na federal |
| H2 | O IIE difere entre as redes (federal > estadual/privada > municipal) | **Confirmada**: federal 94,7; estadual 79,2; privada 73,2; municipal 59,6 |
| H3 | Norte e Nordeste ficam abaixo das demais regiões | **Confirmada** para o IIE (56,4 x 74,3); associação pequena no acesso dos alunos à internet |
| H4 | Escolas com curso técnico têm IIE maior, mesmo dentro da mesma rede | **Parcialmente confirmada**: o efeito cai muito quando se compara dentro da rede |

Quando os quatro fatores entram juntos numa regressão, a **localização (rural x urbana)** é o que mais explica o IIE (ΔR² = 0,108), seguida de região (0,067), rede (0,038) e oferta técnica (0,005).

## Fonte dos dados

| | |
|---|---|
| Base | Microdados do Censo Escolar da Educação Básica 2024 |
| Órgão | INEP — Instituto Nacional de Estudos e Pesquisas Educacionais Anísio Teixeira |
| Link específico do arquivo | https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_2024.zip |
| Página da base | https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar |
| Data de acesso | 01/12/2026 |
| Arquivo / versão | `microdados_censo_escolar_2024.zip` (33.829.396 bytes), com MD5 do CSV principal conferido com o oficial publicado pelo INEP: `04d691fe6d8d744de65f21ed65068ad6` |

O `.zip` traz **dois arquivos da mesma base, e os dois são usados**:

| Arquivo | Uma linha por | Linhas | Colunas | CSV | Parquet (zstd) |
|---|---|---:|---:|---:|---:|
| `microdados_ed_basica_2024.csv` | escola | 215.545 | 426 | 207,83 MB | 28,83 MB |
| `suplemento_cursos_tecnicos_2024.csv` | escola × curso técnico | 27.516 | 29 | 4,50 MB | 0,40 MB |

Os dois se ligam pela chave `CO_ENTIDADE` (código da escola).

### Volume

- **Registros lidos:** 243.061 (215.545 escolas + 27.516 ofertas de curso técnico), com 455 variáveis no total.
- **Tamanho dos arquivos:** `.zip` oficial de 32,26 MB; 212,33 MB de CSV descompactado; 29,23 MB depois de convertido para Parquet.
- **Volume processado:** as 215.545 × 426 células da base principal (91,8 milhões) passam pelo diagnóstico de qualidade em SQL (DuckDB); a base tratada final tem **181.065 escolas ativas × 49 variáveis**, todas usadas nas análises.
- Não há duplicação artificial de registros: duplicados verificados nos dois arquivos (0).

### Recortes (e por quê)

| Recorte | Tamanho | Justificativa | Limitação |
|---|---|---|---|
| Só escolas **em atividade** | 181.065 de 215.545 | As 34.480 paralisadas ou extintas têm, em média, 93% das colunas vazias: não há infraestrutura para medir | A análise vale para a rede escolar que funcionou em 2024 |
| **Brasil inteiro**, sem amostra | 181.065 | O volume cabe na memória depois do Parquet; amostra só reduziria precisão | — |
| Equipamentos **por aluno** | 178.897 | Ficam de fora 1.779 escolas sem matrícula informada e 65 com mais de 2 equipamentos por aluno (valor implausível); 394 já tinham as quantidades vazias ou sentinela | É uma variável descritiva; o IIE não depende dela |
| Amostra de 5.000 escolas (semente 42) | 5.000 | Só para o teste de normalidade: com 181 mil linhas qualquer teste rejeita a normal por diferenças mínimas | Usada **apenas** nesse teste |

## Organização do repositório

Um arquivo por exigência do enunciado, numerado na ordem em que roda. Cada etapa lê o que a anterior gravou e gera as próprias tabelas e gráficos.

```
├── executar_tudo.py            roda tudo na ordem e confere os números com o relatório
├── requirements.txt            bibliotecas e versões
├── src/
│   ├── config.py               parâmetros, variáveis do índice, funções comuns e estilo dos gráficos
│   ├── 01_obtencao.py          download (HTTP), conferência do MD5, CSV → Parquet, medição do volume
│   ├── 02_tratamento.py        diagnóstico em SQL, limpeza, sentinelas, itens derivados, IIE, junção das 2 bases
│   ├── 03_exploratoria.py      descritivas, IIE por grupo e por UF  → G01 a G04
│   ├── 04_normalizacao.py      escalas, forma e teste de invariância → G05
│   └── 05_estatistica.py       hipóteses H1–H4, tamanho de efeito, regressão → G06 a G09
├── dados/
│   ├── brutos/                 .zip do INEP e CSV extraídos (não versionados — baixados pela etapa 01)
│   ├── interim/                CSV convertidos para Parquet, sem limpeza (não versionados)
│   └── processados/            log_limpeza.json (a base tratada escolas_ativas_2024.parquet é gerada pela etapa 02, não versionada)
├── resultados/
│   ├── tabelas/                todas as tabelas em CSV
│   └── graficos/               G01 a G09 em PNG
└── docs/
    └── dicionario_dados.md     descrição de cada coluna da base tratada
```

## Como executar

Requer **Python 3.12 ou superior** (testado no 3.13).

```bash
pip install -r requirements.txt

python executar_tudo.py                     # completo: baixa ~32 MB do INEP e roda as 5 etapas (~30 s depois do download)
python executar_tudo.py --somente-analises  # depois de uma execução completa: refaz só as etapas 03 a 05 (~5 s)
```

Cada etapa também roda sozinha, na ordem: `python -m src.01_obtencao`, `python -m src.02_tratamento`, `python -m src.03_exploratoria`, `python -m src.04_normalizacao`, `python -m src.05_estatistica`.

No final, `executar_tudo.py` compara os números da execução com os publicados no relatório e avisa se algum for diferente.

### Como obter os dados (base grande, fora do Git)

O `.zip` do INEP não vai para o GitHub. A etapa 01 baixa sozinha pelo link oficial. Se o site recusar a conexão:

1. baixe manualmente o arquivo do link acima;
2. coloque-o em `dados/brutos/microdados_censo_escolar_2024.zip`;
3. rode `python executar_tudo.py` (o download é pulado e o MD5 é conferido do mesmo jeito).

## Ambiente e ferramentas

| Ferramenta | Versão | Para quê |
|---|---|---|
| Python | 3.13 | linguagem |
| DuckDB | 2.0.0 | ler o CSV de 208 MB direto do disco, diagnosticar as 426 colunas em SQL e gravar Parquet sem carregar tudo na memória |
| pandas | 3.0.5 | limpeza, criação do índice e agregações |
| PyArrow | 26.0.1 | leitura e gravação de Parquet |
| NumPy | 2.5.3 | cálculos e regressão (mínimos quadrados) |
| SciPy | 1.18.1 | testes estatísticos (Mann-Whitney, Kruskal-Wallis, qui-quadrado, normalidade) |
| Matplotlib / Seaborn | 3.11.2 / 0.13.2 | gráficos |

## Tratamento dos dados (resumo)

Tudo o que é removido ou alterado fica registrado em `dados/processados/log_limpeza.json`.

| Problema encontrado | Tamanho | Decisão |
|---|---:|---|
| Células vazias na base principal | 23,25% | Diagnosticadas por coluna e por situação da escola |
| Escolas paralisadas/extintas (blocos inteiros vazios) | 34.480 | Removidas: não há o que medir |
| Sentinela 88888 em colunas de quantidade (26 colunas na base) | 443 nas colunas usadas | Viram vazio antes de qualquer soma ou média |
| Sentinela 9 em indicadores 0/1 (16 colunas na base) | 0 nas colunas usadas | Verificada e tratada por segurança |
| Banda larga vazia quando a escola não tem internet | 14.294 | Vazio significa "não tem" → 0 |
| Datas no formato SAS (`12FEB2024:00:00:00`) | 181.065 | Convertidas para data; nenhuma inválida |
| Escolas ativas sem matrícula informada | 1.779 | Mantidas no IIE; fora do cálculo por aluno |
| Equipamentos por aluno acima de 2 | 65 | Tratados como implausíveis (vazio) |
| Dados de contato (endereço, telefone, e-mail) | — | Descartados: não são necessários (minimização) |

## Resultados

| Saída | Gerada por | O que mostra |
|---|---|---|
| G01 `g01_qualidade_dados.png` | 03 | Vazios por situação da escola e problemas tratados |
| G02 `g02_itens_infraestrutura.png` | 03 | % de escolas com cada item |
| G03 `g03_distribuicao_iie.png` | 03 | Distribuição do IIE e das três dimensões |
| G04 `g04_iie_por_uf.png` | 03 | IIE médio por UF |
| G05 `g05_normalizacao.png` | 04 | Assimetria e invariância dos testes por postos |
| G06 `g06_urbana_rural_itens.png` | 05 | Diferença urbana x rural item a item |
| G07 `g07_iie_rede_localizacao.png` | 05 | IIE por rede e localização (H1 e H2) |
| G08 `g08_iie_oferta_tecnica.png` | 05 | IIE com e sem curso técnico, por rede (H4) |
| G09 `g09_tamanho_efeito.png` | 05 | Tamanho de efeito de cada fator e ΔR² da regressão |
| `iie_por_grupo.csv`, `iie_por_uf.csv`, `itens_por_*.csv` | 03 | Médias do índice e dos itens |
| `normalizacao_*.csv` | 04 | Escalas, forma e teste de invariância |
| `hipotese_h*.csv`, `tamanho_efeito_fatores.csv`, `regressao_*.csv`, `veredito_hipoteses.csv` | 05 | Testes, efeitos e veredito |

## Limitações

- Os itens do Censo são **declarados pela escola** e dizem se o item existe, não se funciona bem.
- O IIE dá o mesmo peso a cada dimensão; outros pesos mudariam os valores do índice.
- Os resultados são **associações**, não causas.
- A rede federal e as escolas rurais privadas têm poucos casos (708 e 703), o que pede cautela nessas comparações.
