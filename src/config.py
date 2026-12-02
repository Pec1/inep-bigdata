"""
config.py — parâmetros, funções comuns e estilo dos gráficos do projeto "Além do Giz".
As etapas 01 a 05 só importam este arquivo e se comunicam pelos arquivos em disco.
"""
import json
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # gera os PNG sem abrir janela
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

# ---------------------------------------------------------------- fonte dos dados
# Censo Escolar 2024 (INEP): um .zip com a base principal (1 linha por escola),
# o suplemento de cursos técnicos (1 linha por escola × curso) e o MD5 oficial.
ANO = 2024
URL_CENSO = "https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_2024.zip"
DATA_ACESSO = "01/11/2026"
CSV_PRINCIPAL = "microdados_ed_basica_2024.csv"
CSV_SUPLEMENTO = "suplemento_cursos_tecnicos_2024.csv"
ARQ_MD5 = "md5_microdados_ed_basica_2024.txt"
SENTINELA_QT = 88888        # QT_*: "não se aplica / não informado"
SENTINELA_IN = 9            # IN_* (0/1): "não informado"
LIMITE_EQUIP_POR_ALUNO = 2  # acima disso o valor é implausível

# ---------------------------------------------------------------- pastas
RAIZ = Path(__file__).resolve().parents[1]
DIR_BRUTOS = RAIZ / "dados" / "brutos"
DIR_EXTRAIDOS = DIR_BRUTOS / "extraidos"
DIR_INTERIM = RAIZ / "dados" / "interim"            # Parquet sem limpeza
DIR_PROCESSADOS = RAIZ / "dados" / "processados"    # base tratada
DIR_TABELAS = RAIZ / "resultados" / "tabelas"
DIR_GRAFICOS = RAIZ / "resultados" / "graficos"
ZIP_CENSO = DIR_BRUTOS / "microdados_censo_escolar_2024.zip"
PARQUET_PRINCIPAL = DIR_INTERIM / "microdados_ed_basica_2024.parquet"
PARQUET_SUPLEMENTO = DIR_INTERIM / "suplemento_cursos_tecnicos_2024.parquet"
ARQ_LOG = DIR_PROCESSADOS / "log_limpeza.json"

# ---------------------------------------------------------------- índice (IIE, 0 a 100)
# Média de 3 dimensões com o mesmo peso; cada dimensão é a % de itens presentes.
# Itens derivados na etapa 02: ESGOTO_ADEQUADO (rede pública ou fossa séptica —
# só "rede pública" puniria a escola rural), LIXO_ADEQUADO (coleta ou destino
# público), ENERGIA_DISPONIVEL e EQUIP_ALUNOS (≥ 1 computador/tablet p/ alunos).
DIMENSOES = {
    "BASICA": ["IN_AGUA_POTAVEL", "ENERGIA_DISPONIVEL", "ESGOTO_ADEQUADO", "IN_BANHEIRO", "LIXO_ADEQUADO"],
    "PEDAGOGICA": ["IN_BIBLIOTECA_SALA_LEITURA", "IN_LABORATORIO_CIENCIAS", "IN_LABORATORIO_INFORMATICA",
                   "IN_QUADRA_ESPORTES", "IN_REFEITORIO"],
    "DIGITAL": ["IN_INTERNET", "IN_INTERNET_ALUNOS", "IN_BANDA_LARGA", "EQUIP_ALUNOS"],
}
ITENS_INFRA = [i for itens in DIMENSOES.values() for i in itens]
ROTULO_DIMENSAO = {"BASICA": "Básica", "PEDAGOGICA": "Pedagógica", "DIGITAL": "Digital"}
ROTULO_ITEM = {
    "IN_AGUA_POTAVEL": "Água potável", "ENERGIA_DISPONIVEL": "Energia elétrica",
    "ESGOTO_ADEQUADO": "Esgoto adequado", "IN_BANHEIRO": "Banheiro",
    "LIXO_ADEQUADO": "Destino adequado do lixo", "IN_BIBLIOTECA_SALA_LEITURA": "Biblioteca/sala de leitura",
    "IN_LABORATORIO_CIENCIAS": "Lab. de ciências", "IN_LABORATORIO_INFORMATICA": "Lab. de informática",
    "IN_QUADRA_ESPORTES": "Quadra de esportes", "IN_REFEITORIO": "Refeitório",
    "IN_INTERNET": "Internet (qualquer uso)", "IN_INTERNET_ALUNOS": "Internet para os alunos",
    "IN_BANDA_LARGA": "Banda larga", "EQUIP_ALUNOS": "Computador/tablet p/ alunos",
}

# ---------------------------------------------------------------- colunas lidas (minimização: sem contatos)
COLS_EQUIP = ["QT_DESKTOP_ALUNO", "QT_COMP_PORTATIL_ALUNO", "QT_TABLET_ALUNO"]
COLS_ID = ["CO_ENTIDADE", "NO_ENTIDADE", "CO_REGIAO", "NO_REGIAO", "CO_UF", "SG_UF", "CO_MUNICIPIO", "NO_MUNICIPIO",
           "TP_DEPENDENCIA", "TP_LOCALIZACAO", "TP_SITUACAO_FUNCIONAMENTO", "DT_ANO_LETIVO_INICIO", "DT_ANO_LETIVO_TERMINO"]
COLS_IN = [c for c in ITENS_INFRA if c.startswith("IN_")] + [
    "IN_ENERGIA_INEXISTENTE", "IN_ESGOTO_REDE_PUBLICA", "IN_ESGOTO_FOSSA_SEPTICA",
    "IN_LIXO_SERVICO_COLETA", "IN_LIXO_DESTINO_FINAL_PUBLICO"]
COLS_QT = ["QT_MAT_BAS", "QT_DOC_BAS", "QT_SALAS_UTILIZADAS", *COLS_EQUIP]

# ---------------------------------------------------------------- códigos do INEP
MAPA_DEPENDENCIA = {1: "Federal", 2: "Estadual", 3: "Municipal", 4: "Privada"}
MAPA_LOCALIZACAO = {1: "Urbana", 2: "Rural"}
MAPA_SITUACAO = {1: "Em atividade", 2: "Paralisada", 3: "Extinta (no ano)", 4: "Extinta em anos anteriores"}
ORDEM_REDE = ["Municipal", "Estadual", "Federal", "Privada"]
ORDEM_REGIAO = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]
SEMENTE = 42
TAMANHO_AMOSTRA = 5_000  # só para o teste de normalidade

# ---------------------------------------------------------------- números do relatório (conferidos no final)
REFERENCIA_LOG = {  # (seção do log, chave): valor
    ("principal", "linhas_iniciais"): 215_545, ("principal", "colunas_iniciais"): 426,
    ("principal", "escolas_inativas_removidas"): 34_480, ("principal", "escolas_ativas"): 181_065,
    ("principal", "sentinelas_88888_tratadas"): 443, ("principal", "banda_larga_vazia_sem_internet"): 14_294,
    ("suplemento", "linhas_iniciais"): 27_516, ("suplemento", "escolas_com_oferta_tecnica"): 10_199,
}
REFERENCIA_TABELAS = {  # (tabela, filtro, coluna): valor
    ("g03_distribuicao_iie", "categoria == 'Brasil'", "IIE_medio"): 66.15,
    ("g03_distribuicao_iie", "categoria == 'Urbana'", "IIE_medio"): 73.35,
    ("g03_distribuicao_iie", "categoria == 'Rural'", "IIE_medio"): 47.94,
    ("g03_distribuicao_iie", "categoria == 'Federal'", "IIE_medio"): 94.65,
    ("g03_distribuicao_iie", "categoria == 'Municipal'", "IIE_medio"): 59.57,
    ("g03_distribuicao_iie", "categoria == 'Norte'", "IIE_medio"): 46.91,
    ("g03_distribuicao_iie", "categoria == 'Sul'", "IIE_medio"): 75.22,
    ("g07_iie_rede_localizacao", "rede == 'Todas' and variavel == 'IIE'", "r_rank_biserial"): 0.642,
    ("g09_tamanho_efeito", "medida == 'epsilon2' and item == 'Localização'", "valor"): 0.252,
    ("g09_tamanho_efeito", "medida == 'epsilon2' and item == 'Rede'", "valor"): 0.173,
    ("g09_tamanho_efeito", "medida == 'R2'", "valor"): 0.4369,
    ("g05_normalizacao", "transformacao == 'z-score'", "H_kruskal"): 19989.9655,
}


# ---------------------------------------------------------------- leitura e gravação
def garantir_pastas() -> None:
    for pasta in (DIR_BRUTOS, DIR_INTERIM, DIR_PROCESSADOS, DIR_TABELAS, DIR_GRAFICOS):
        pasta.mkdir(parents=True, exist_ok=True)


def salvar_base(df: pd.DataFrame, nome: str) -> None:
    df.to_parquet(DIR_PROCESSADOS / f"{nome}.parquet", index=False, compression="zstd")


def ler_base(nome: str) -> pd.DataFrame:
    return pd.read_parquet(DIR_PROCESSADOS / f"{nome}.parquet")


def salvar_tabela(df: pd.DataFrame, nome: str) -> None:
    df.to_csv(DIR_TABELAS / f"{nome}.csv", index=False, encoding="utf-8")


def ler_tabela(nome: str) -> pd.DataFrame:
    return pd.read_csv(DIR_TABELAS / f"{nome}.csv")


def tamanho_mb(caminho: Path) -> float:
    return round(Path(caminho).stat().st_size / 1024 ** 2, 2)


def extrair_do_zip(nome_arquivo: str) -> Path:
    """Extrai um arquivo do .zip do INEP (achado pelo fim do nome); pula se já extraído."""
    with zipfile.ZipFile(ZIP_CENSO) as zf:
        info = next((i for i in zf.infolist() if i.filename.lower().endswith(nome_arquivo.lower())), None)
        if info is None:
            raise FileNotFoundError(f"{nome_arquivo} não está dentro de {ZIP_CENSO.name}")
        saida = DIR_EXTRAIDOS / Path(info.filename).name
        if not (saida.exists() and saida.stat().st_size == info.file_size):
            DIR_EXTRAIDOS.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as origem, open(saida, "wb") as alvo:
                while bloco := origem.read(16 * 1024 ** 2):
                    alvo.write(bloco)
    return saida


def ler_csv_inep(caminho_csv: Path) -> str:
    """Trecho SQL do DuckDB: CSV do INEP (latin-1, ';') lido todo como texto; os tipos vêm na etapa 02."""
    return f"read_csv('{caminho_csv.as_posix()}', delim=';', header=true, encoding='latin-1', all_varchar=true)"


# ---------------------------------------------------------------- log da limpeza (fonte do G01 e da conferência)
def ler_log() -> dict:
    return json.loads(ARQ_LOG.read_text(encoding="utf-8")) if ARQ_LOG.exists() else {}


def registrar_log(secao: str, dados: dict) -> None:
    log = ler_log()
    log[secao] = {**log.get(secao, {}), **dados}
    ARQ_LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


# ---------------------------------------------------------------- estilo dos gráficos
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
        "grid.color": PALETA["grade"], "xtick.color": PALETA["tinta_sec"], "ytick.color": PALETA["tinta_sec"],
        "text.color": PALETA["tinta"], "font.family": "DejaVu Sans",
    })


def salvar_figura(fig, nome: str) -> None:
    fig.savefig(DIR_GRAFICOS / f"{nome}.png")
    plt.close(fig)