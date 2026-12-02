"""
config.py — Configuração comum a todas as etapas do projeto "Além do Giz".

Tem três partes:
  A. PARÂMETROS ......... ano, pastas, link do INEP, variáveis, rótulos.
  B. FUNÇÕES COMUNS ..... ler e gravar bases e tabelas, extrair do .zip, log da limpeza.
  C. ESTILO DOS GRÁFICOS  cores, formatação de números e como salvar as figuras.

As etapas (01 a 05) só importam este arquivo; nenhuma depende da outra no
código, só dos arquivos que a etapa anterior gravou em disco.
"""
import json
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # gera os PNG sem abrir janela (funciona em qualquer máquina)
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

# ############################################################################
# PARTE A — PARÂMETROS
# ############################################################################

# ============================================================================
# FONTE DOS DADOS
# Microdados do Censo Escolar da Educação Básica 2024 (INEP). Um único .zip
# oficial traz dois arquivos da mesma base, os dois usados no projeto:
#   microdados_ed_basica_2024.csv ........ 1 linha por escola (base principal)
#   suplemento_cursos_tecnicos_2024.csv .. 1 linha por escola × curso técnico
# O .zip também traz o MD5 oficial do CSV principal, conferido na etapa 01.
# ============================================================================
ANO = 2024
URL_CENSO = "https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_2024.zip"
PAGINA_CENSO = ("https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/"
                "microdados/censo-escolar")
DATA_ACESSO = "01/12/2026"
CSV_PRINCIPAL = "microdados_ed_basica_2024.csv"
CSV_SUPLEMENTO = "suplemento_cursos_tecnicos_2024.csv"
ARQ_MD5 = "md5_microdados_ed_basica_2024.txt"
ENCODING_INEP = "latin-1"   # os CSV do INEP vêm em ISO-8859-1
SEPARADOR_INEP = ";"
SENTINELA_QT = 88888        # em variáveis QT_*: "não se aplica / não informado"
SENTINELA_IN = 9            # em variáveis IN_* (0/1): "não informado"
LIMITE_EQUIP_POR_ALUNO = 2  # acima disso o valor é tratado como implausível

# ============================================================================
# PASTAS
# ============================================================================
RAIZ = Path(__file__).resolve().parents[1]
DIR_BRUTOS = RAIZ / "dados" / "brutos"            # .zip oficial (não versionado)
DIR_EXTRAIDOS = DIR_BRUTOS / "extraidos"          # CSV extraídos do .zip
DIR_INTERIM = RAIZ / "dados" / "interim"          # CSV convertidos para Parquet, sem limpeza
DIR_PROCESSADOS = RAIZ / "dados" / "processados"  # base tratada usada nas análises
DIR_TABELAS = RAIZ / "resultados" / "tabelas"
DIR_GRAFICOS = RAIZ / "resultados" / "graficos"
ZIP_CENSO = DIR_BRUTOS / "microdados_censo_escolar_2024.zip"
PARQUET_PRINCIPAL = DIR_INTERIM / "microdados_ed_basica_2024.parquet"
PARQUET_SUPLEMENTO = DIR_INTERIM / "suplemento_cursos_tecnicos_2024.parquet"
ARQ_LOG = DIR_PROCESSADOS / "log_limpeza.json"

# ============================================================================
# ÍNDICE DE INFRAESTRUTURA ESCOLAR (IIE, 0 a 100)
# Três dimensões com o mesmo peso. Cada dimensão é a % de itens que a escola
# possui; o IIE é a média das três. Assim nenhuma dimensão pesa mais só por
# ter mais itens.
#   Básica ...... condições mínimas de funcionamento
#   Pedagógica .. espaços de ensino além da sala de aula
#   Digital ..... conectividade e equipamentos para os alunos
# Quatro itens são DERIVADOS na etapa 02 (não existem prontos no INEP):
#   ESGOTO_ADEQUADO ..... rede pública OU fossa séptica (critério de
#                         saneamento adequado do IBGE). Usar só "rede pública"
#                         puniria a escola rural, onde a fossa séptica é a
#                         solução correta;
#   LIXO_ADEQUADO ....... coleta OU destinação final pública (pelo mesmo motivo);
#   ENERGIA_DISPONIVEL .. a escola tem alguma fonte de energia (rede pública,
#                         gerador ou renovável);
#   EQUIP_ALUNOS ........ pelo menos 1 computador ou tablet para uso dos alunos,
#                         calculado das quantidades QT_* depois de tratar a
#                         sentinela 88888.
# ============================================================================
DIMENSOES = {
    "BASICA": ["IN_AGUA_POTAVEL", "ENERGIA_DISPONIVEL", "ESGOTO_ADEQUADO",
               "IN_BANHEIRO", "LIXO_ADEQUADO"],
    "PEDAGOGICA": ["IN_BIBLIOTECA_SALA_LEITURA", "IN_LABORATORIO_CIENCIAS",
                   "IN_LABORATORIO_INFORMATICA", "IN_QUADRA_ESPORTES", "IN_REFEITORIO"],
    "DIGITAL": ["IN_INTERNET", "IN_INTERNET_ALUNOS", "IN_BANDA_LARGA", "EQUIP_ALUNOS"],
}
ITENS_INFRA = [item for itens in DIMENSOES.values() for item in itens]
ROTULO_DIMENSAO = {"BASICA": "Básica", "PEDAGOGICA": "Pedagógica", "DIGITAL": "Digital", "IIE": "IIE (geral)"}
ROTULO_ITEM = {
    "IN_AGUA_POTAVEL": "Água potável", "ENERGIA_DISPONIVEL": "Energia elétrica",
    "ESGOTO_ADEQUADO": "Esgoto adequado", "IN_BANHEIRO": "Banheiro",
    "LIXO_ADEQUADO": "Destino adequado do lixo", "IN_BIBLIOTECA_SALA_LEITURA": "Biblioteca/sala de leitura",
    "IN_LABORATORIO_CIENCIAS": "Lab. de ciências", "IN_LABORATORIO_INFORMATICA": "Lab. de informática",
    "IN_QUADRA_ESPORTES": "Quadra de esportes", "IN_REFEITORIO": "Refeitório",
    "IN_INTERNET": "Internet (qualquer uso)", "IN_INTERNET_ALUNOS": "Internet para os alunos",
    "IN_BANDA_LARGA": "Banda larga", "EQUIP_ALUNOS": "Computador/tablet p/ alunos",
}
COLS_EQUIP = ["QT_DESKTOP_ALUNO", "QT_COMP_PORTATIL_ALUNO", "QT_TABLET_ALUNO"]

# ============================================================================
# COLUNAS MANTIDAS NA BASE TRATADA
# Das 426 colunas, ficam só as necessárias para a pergunta (minimização):
# endereço, telefone, CEP e os demais campos de contato saem.
# ============================================================================
COLS_ID = ["CO_ENTIDADE", "NO_ENTIDADE", "CO_REGIAO", "NO_REGIAO", "CO_UF", "SG_UF",
           "CO_MUNICIPIO", "NO_MUNICIPIO", "TP_DEPENDENCIA", "TP_LOCALIZACAO",
           "TP_SITUACAO_FUNCIONAMENTO", "DT_ANO_LETIVO_INICIO", "DT_ANO_LETIVO_TERMINO"]
ITENS_DERIVADOS = ["ENERGIA_DISPONIVEL", "ESGOTO_ADEQUADO", "LIXO_ADEQUADO", "EQUIP_ALUNOS"]
COLS_FONTE_DERIVADOS = ["IN_ENERGIA_INEXISTENTE", "IN_ESGOTO_REDE_PUBLICA", "IN_ESGOTO_FOSSA_SEPTICA",
                        "IN_LIXO_SERVICO_COLETA", "IN_LIXO_DESTINO_FINAL_PUBLICO"]
COLS_IN_ORIGINAIS = [c for c in ITENS_INFRA if c not in ITENS_DERIVADOS] + COLS_FONTE_DERIVADOS
COLS_QT = ["QT_MAT_BAS", "QT_DOC_BAS", "QT_SALAS_UTILIZADAS", *COLS_EQUIP]
COLS_LEITURA = COLS_ID + COLS_IN_ORIGINAIS + COLS_QT

# ============================================================================
# CÓDIGOS DO INEP
# ============================================================================
MAPA_DEPENDENCIA = {1: "Federal", 2: "Estadual", 3: "Municipal", 4: "Privada"}
MAPA_LOCALIZACAO = {1: "Urbana", 2: "Rural"}
MAPA_SITUACAO = {1: "Em atividade", 2: "Paralisada", 3: "Extinta (no ano)", 4: "Extinta em anos anteriores"}
ORDEM_REDE = ["Municipal", "Estadual", "Federal", "Privada"]
ORDEM_REGIAO = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]

# ============================================================================
# PARÂMETROS DAS ANÁLISES
# ============================================================================
SEMENTE = 42
TAMANHO_AMOSTRA_TESTE_FORMA = 5_000  # teste de normalidade numa amostra (com n enorme todo teste rejeita)

# Valores publicados no relatório, conferidos por executar_tudo.py ao final.
REFERENCIA_RELATORIO = {
    ("principal", "linhas_iniciais"): 215_545,
    ("principal", "colunas_iniciais"): 426,
    ("principal", "escolas_inativas_removidas"): 34_480,
    ("principal", "escolas_ativas"): 181_065,
    ("principal", "sentinelas_88888_tratadas"): 443,
    ("principal", "banda_larga_vazia_sem_internet_preenchida_0"): 14_294,
    ("suplemento", "linhas_iniciais"): 27_516,
    ("suplemento", "escolas_com_oferta_tecnica"): 10_199,
}
REFERENCIA_RESULTADOS = {  # (tabela, coluna-chave, valor-chave, coluna): valor
    ("iie_por_grupo", "categoria", "Brasil", "IIE_medio"): 66.15,
    ("iie_por_grupo", "categoria", "Urbana", "IIE_medio"): 73.35,
    ("iie_por_grupo", "categoria", "Rural", "IIE_medio"): 47.94,
    ("iie_por_grupo", "categoria", "Federal", "IIE_medio"): 94.65,
    ("iie_por_grupo", "categoria", "Municipal", "IIE_medio"): 59.57,
    ("iie_por_grupo", "categoria", "Norte", "IIE_medio"): 46.91,
    ("iie_por_grupo", "categoria", "Sul", "IIE_medio"): 75.22,
    ("tamanho_efeito_fatores", "rotulo", "Localização", "epsilon2"): 0.252,
    ("tamanho_efeito_fatores", "rotulo", "Rede", "epsilon2"): 0.173,
    ("regressao_contribuicao", "fator", "Modelo completo (R²)", "delta_R2"): 0.4369,
    ("normalizacao_invariancia", "transformacao", "z-score", "H_kruskal"): 19989.9655,
}


# ############################################################################
# PARTE B — FUNÇÕES COMUNS
# ############################################################################

# ============================================================================
# PASTAS, LEITURA E GRAVAÇÃO
# A base tratada vai para dados/processados/ em Parquet (formato colunar que o
# enunciado prioriza). Tabelas de resultado vão para resultados/tabelas/.
# ============================================================================
def garantir_pastas() -> None:
    for pasta in (DIR_BRUTOS, DIR_INTERIM, DIR_PROCESSADOS, DIR_TABELAS, DIR_GRAFICOS):
        pasta.mkdir(parents=True, exist_ok=True)


def salvar_base(df: pd.DataFrame, nome: str) -> None:
    df.to_parquet(DIR_PROCESSADOS / f"{nome}.parquet", index=False, compression="zstd")


def ler_base(nome: str) -> pd.DataFrame:
    return pd.read_parquet(DIR_PROCESSADOS / f"{nome}.parquet")


def salvar_tabela(df: pd.DataFrame, nome: str, index: bool = False) -> None:
    df.to_csv(DIR_TABELAS / f"{nome}.csv", index=index, encoding="utf-8")


def ler_tabela(nome: str, **kwargs) -> pd.DataFrame:
    return pd.read_csv(DIR_TABELAS / f"{nome}.csv", **kwargs)


# ============================================================================
# ARQUIVOS DO INEP
# extrair_do_zip: o INEP muda a estrutura de pastas dos .zip entre anos, por
#   isso cada arquivo é localizado pelo FINAL do nome. Copia só esse arquivo,
#   em blocos de 16 MB, e pula se ele já estiver extraído com o tamanho certo.
# ler_csv_inep: trecho SQL do DuckDB que lê um CSV do INEP com tudo como
#   texto (all_varchar), para o DuckDB não "chutar" tipos errados — CEP e
#   códigos com zeros à esquerda, por exemplo. Os tipos são convertidos na
#   etapa 02, de forma explícita.
# ============================================================================
def extrair_do_zip(nome_arquivo: str, caminho_zip: Path = ZIP_CENSO, destino: Path = DIR_EXTRAIDOS) -> Path:
    with zipfile.ZipFile(caminho_zip) as zf:
        info = next((i for i in zf.infolist() if i.filename.lower().endswith(nome_arquivo.lower())), None)
        if info is None:
            raise FileNotFoundError(f"{nome_arquivo} não encontrado dentro de {caminho_zip}")
        saida = destino / Path(info.filename).name
        if saida.exists() and saida.stat().st_size == info.file_size:
            return saida
        destino.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as origem, open(saida, "wb") as alvo:
            while bloco := origem.read(16 * 1024 * 1024):
                alvo.write(bloco)
    return saida


def ler_csv_inep(caminho_csv: Path) -> str:
    return (f"read_csv('{caminho_csv.as_posix()}', delim='{SEPARADOR_INEP}', "
            f"header=true, encoding='{ENCODING_INEP}', all_varchar=true)")


def tamanho_mb(caminho: Path) -> float:
    return round(Path(caminho).stat().st_size / 1024 ** 2, 2)


# ============================================================================
# LOG DA LIMPEZA
# Cada etapa grava seus números numa seção de dados/processados/log_limpeza.json.
# Desse arquivo saem o gráfico G01 e a conferência final com o relatório.
# ============================================================================
def ler_log() -> dict:
    if ARQ_LOG.exists():
        return json.loads(ARQ_LOG.read_text(encoding="utf-8"))
    return {}


def registrar_log(secao: str, dados: dict) -> None:
    log = ler_log()
    log[secao] = {**log.get(secao, {}), **dados}
    ARQ_LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


# ############################################################################
# PARTE C — ESTILO DOS GRÁFICOS
# PALETA tem ordem fixa e foi validada para daltonismo. CORES_REGIAO e
# CORES_REDE dão sempre a mesma cor para a mesma categoria em todos os
# gráficos. br() e milhar() escrevem números no padrão brasileiro.
# ############################################################################
PALETA = {"azul": "#2a78d6", "laranja": "#eb6834", "agua": "#1baf7a", "roxo": "#8a5cd1",
          "amarelo": "#d9a21b", "vermelho": "#e34948", "cinza": "#898781", "cinza_claro": "#c3c2b7",
          "tinta": "#0b0b0b", "tinta_sec": "#52514e", "grade": "#e1e0d9", "fundo": "#fcfcfb"}
CORES_LOCALIZACAO = {"Urbana": PALETA["azul"], "Rural": PALETA["laranja"]}
CORES_DIMENSAO = {"BASICA": PALETA["azul"], "PEDAGOGICA": PALETA["laranja"], "DIGITAL": PALETA["agua"]}
CORES_REGIAO = {"Norte": PALETA["agua"], "Nordeste": PALETA["laranja"], "Centro-Oeste": PALETA["amarelo"],
                "Sudeste": PALETA["azul"], "Sul": PALETA["roxo"]}


def br(texto: str) -> str:
    return texto.replace(".", ",")


def milhar(valor: int) -> str:
    return f"{valor:,}".replace(",", ".")


def estilo_graficos() -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
        "figure.facecolor": PALETA["fundo"], "axes.facecolor": PALETA["fundo"],
        "axes.edgecolor": PALETA["cinza_claro"], "axes.labelcolor": PALETA["tinta_sec"],
        "axes.titleweight": "bold", "axes.titlesize": 13, "axes.titlecolor": PALETA["tinta"],
        "grid.color": PALETA["grade"], "grid.linewidth": 0.8,
        "xtick.color": PALETA["tinta_sec"], "ytick.color": PALETA["tinta_sec"],
        "text.color": PALETA["tinta"], "font.family": "DejaVu Sans",
    })


def salvar_figura(fig, nome: str) -> None:
    fig.savefig(DIR_GRAFICOS / f"{nome}.png")
    plt.close(fig)
