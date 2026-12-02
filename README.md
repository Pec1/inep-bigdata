# Além do Giz — Desigualdade de infraestrutura nas escolas brasileiras (Censo Escolar 2024)

Trabalho da **AV3 de Análises de Negócios com Uso de Big Data** (UNIJORGE).

**Integrantes:** Davi Ribeiro Claros · Gustavo Machado da Silva · Paulo Victor Lima · Thaís Bitencourt Portela

**Vídeo de apresentação:** _[colar aqui o link do vídeo — acesso sem pedir permissão]_

---

rm -rf resultados/tabelas/* resultados/graficos/* dados/interim dados/brutos/extraidos dados/processados/*.parquet dados/processados/log_limpeza.json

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

Um arquivo por exigência do enunciado, numerado na ordem em que roda. Cada etapa lê o que a anterior gravou; cada gráfico sai com uma tabela de mesmo nome com os números que ele mostra.

```
├── executar_tudo.py            roda tudo na ordem e confere os números com o relatório
├── requirements.txt            bibliotecas e versões
├── src/
│   ├── config.py               parâmetros, variáveis do índice, funções comuns e estilo dos gráficos
│   ├── 01_obtencao.py          extração do .zip, conferência do MD5, CSV → Parquet, medição do volume
│   ├── 02_tratamento.py        diagnóstico em SQL, limpeza, sentinelas, itens derivados, IIE, junção das 2 bases
│   ├── 03_exploratoria.py      qualidade, itens, distribuição do IIE e IIE por UF → G01 a G04
│   ├── 04_normalizacao.py      escalas, forma e teste de invariância → G05
│   └── 05_estatistica.py       hipóteses H1–H4, tamanho de efeito, regressão → G06 a G09
├── dados/
│   ├── brutos/                 .zip oficial do INEP (32 MB, versionado); CSV extraídos em extraidos/ (não versionados)
│   ├── interim/                CSV convertidos para Parquet, sem limpeza (não versionados)
│   └── processados/            log_limpeza.json (a base tratada escolas_ativas_2024.parquet é gerada pela etapa 02, não versionada)
├── resultados/
│   ├── tabelas/                g01 a g09 em CSV — uma tabela por gráfico
│   └── graficos/               G01 a G09 em PNG
└── docs/
    └── dicionario_dados.md     descrição de cada coluna da base tratada
```

## Como executar

Requer **Python 3.12 ou superior** (testado no 3.13).

```bash
pip install -r requirements.txt

python executar_tudo.py                     # completo: as 5 etapas a partir do .zip do INEP (~30 s)
python executar_tudo.py --somente-analises  # depois de uma execução completa: refaz só as etapas 03 a 05 (~5 s)
```

Cada etapa também roda sozinha, na ordem: `python -m src.01_obtencao`, `python -m src.02_tratamento`, `python -m src.03_exploratoria`, `python -m src.04_normalizacao`, `python -m src.05_estatistica`.

No final, `executar_tudo.py` compara os números da execução com os publicados no relatório e avisa se algum for diferente.

### Como obter os dados

O `.zip` oficial do INEP (32 MB) já está no repositório, em `dados/brutos/microdados_censo_escolar_2024.zip`, e a etapa 01 confere o MD5 do CSV principal com o publicado pelo INEP. Os CSV extraídos (212 MB) não vão para o Git, porque passam do limite de 100 MB por arquivo do GitHub; eles são gerados a partir do `.zip` na execução.

Se o `.zip` não estiver na pasta, baixe-o pelo link oficial acima e salve-o com esse mesmo nome. O site do INEP costuma recusar conexões de fora do Brasil (GitHub Codespaces, Google Colab); nesse caso, baixe pelo navegador e envie o arquivo para a pasta.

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
| Células vazias na base principal | 23,25% | Medidas nas 426 colunas e por situação da escola |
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
| G07 `g07_iie_rede_localizacao.png` | 05 | IIE por rede e localização (H1) |
| G08 `g08_iie_oferta_tecnica.png` | 05 | IIE com e sem curso técnico, por rede (H4) |
| G09 `g09_tamanho_efeito.png` | 05 | Tamanho de efeito de cada fator, H2, H3 e regressão (ΔR²) |

Cada gráfico tem em `resultados/tabelas/` uma tabela com o mesmo nome (`g01_qualidade_dados.csv` a `g09_tamanho_efeito.csv`) com todos os números que ele mostra e os testes estatísticos da hipótese correspondente: H1 em `g07`, H4 em `g08`, e H2, H3 e a regressão em `g09`. O volume dos arquivos e o diagnóstico completo da limpeza ficam em `dados/processados/log_limpeza.json`.

## Limitações

- Os itens do Censo são **declarados pela escola** e dizem se o item existe, não se funciona bem.
- O IIE dá o mesmo peso a cada dimensão; outros pesos mudariam os valores do índice.
- Os resultados são **associações**, não causas.
- A rede federal e as escolas rurais privadas têm poucos casos (708 e 703), o que pede cautela nessas comparações.