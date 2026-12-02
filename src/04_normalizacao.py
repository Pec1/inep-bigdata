"""
ETAPA 04 — AVALIAÇÃO DA NECESSIDADE DE NORMALIZAÇÃO
(enunciado: "avaliação da necessidade de normalização dos dados")

Entrada: dados/processados/escolas_ativas_2024.parquet
Saída:   resultados/tabelas/normalizacao_escalas.csv,
         resultados/tabelas/normalizacao_invariancia.csv e o gráfico G05.

A pergunta desta etapa é: precisamos reescalar alguma variável antes dos
testes da etapa 05? Respondemos em três passos:
  1. ESCALA E FORMA — compara a escala (mín/máx/desvio) e a assimetria de cada
     variável e testa se a distribuição é normal (D'Agostino), numa amostra de
     5.000 escolas, porque com 181 mil linhas qualquer teste rejeita a
     normalidade por diferenças mínimas.
  2. INVARIÂNCIA — os testes da etapa 05 (Mann-Whitney e Kruskal-Wallis) usam
     POSTOS (a ordem dos valores), não os valores em si. Qualquer
     transformação que preserve a ordem (log, z-score, min-max) não muda o
     resultado. Mostramos isso recalculando o Kruskal-Wallis com a variável
     bruta e com as três transformações: o H sai idêntico.
  3. DECISÃO — o IIE já nasce numa escala comum (0 a 100, cada dimensão em %),
     então não é normalizado. A variável muito assimétrica (equipamentos por
     aluno) é descrita com mediana e testada por postos, sem transformação.

Rodar só esta etapa:  python -m src.04_normalizacao
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter
from scipy import stats

from src import config
from src.config import PALETA, br, milhar

VARIAVEIS = {
    "IIE": "IIE (0 a 100)",
    "DIM_BASICA": "Dimensão básica (%)",
    "DIM_PEDAGOGICA": "Dimensão pedagógica (%)",
    "DIM_DIGITAL": "Dimensão digital (%)",
    "EQUIP_POR_ALUNO": "Equipamentos por aluno",
    "QT_MAT_BAS": "Matrículas (educação básica)",
    "QT_DOC_BAS": "Docentes (educação básica)",
}


# ============================================================================
# 1. ESCALA E FORMA
# ============================================================================
def escalas_e_forma(base: pd.DataFrame) -> pd.DataFrame:
    amostra = base.sample(config.TAMANHO_AMOSTRA_TESTE_FORMA, random_state=config.SEMENTE)
    linhas = []
    for col, rotulo in VARIAVEIS.items():
        serie = base[col].dropna()
        teste = stats.normaltest(amostra[col].dropna())
        linhas.append({
            "variavel": col, "descricao": rotulo, "n": len(serie),
            "minimo": round(serie.min(), 3), "maximo": round(serie.max(), 3),
            "media": round(serie.mean(), 3), "mediana": round(serie.median(), 3),
            "desvio_padrao": round(serie.std(), 3),
            "assimetria": round(stats.skew(serie), 2),
            "p_normalidade_amostra": float(f"{teste.pvalue:.3g}"),
            "normal_a_5pct": bool(teste.pvalue >= 0.05),
        })
    return pd.DataFrame(linhas)


# ============================================================================
# 2. INVARIÂNCIA DOS TESTES POR POSTOS
# Kruskal-Wallis de EQUIP_POR_ALUNO por região com a variável bruta e com
# log1p, z-score e min-max. Como as quatro versões têm a mesma ordem, H e p
# precisam sair iguais — e saem.
# ============================================================================
def invariancia(base: pd.DataFrame) -> pd.DataFrame:
    df = base[["NO_REGIAO", "EQUIP_POR_ALUNO"]].dropna()
    x = df["EQUIP_POR_ALUNO"]
    versoes = {
        "bruta": x,
        "log1p": np.log1p(x),
        "z-score": (x - x.mean()) / x.std(),
        "min-max": (x - x.min()) / (x.max() - x.min()),
    }
    linhas = []
    for nome, v in versoes.items():
        grupos = [v[df["NO_REGIAO"] == r] for r in config.ORDEM_REGIAO]
        h, p = stats.kruskal(*grupos)
        linhas.append({"transformacao": nome, "n": len(v), "H_kruskal": round(h, 4), "p_valor": float(f"{p:.3g}"),
                       "media": round(v.mean(), 4), "desvio_padrao": round(v.std(), 4)})
    return pd.DataFrame(linhas)


# ============================================================================
# 3. GRÁFICO G05 — à esquerda, a forma da variável mais assimétrica; à
# direita, o H do Kruskal-Wallis nas quatro versões (bruta, log, z, min-max).
# ============================================================================
def g05_normalizacao(base: pd.DataFrame, escalas: pd.DataFrame, inv: pd.DataFrame) -> None:
    x = base["EQUIP_POR_ALUNO"].dropna()
    assim = escalas.set_index("variavel").loc["EQUIP_POR_ALUNO", "assimetria"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3), gridspec_kw={"width_ratios": [1.15, 1]})
    ax1.hist(x, bins=60, color=PALETA["azul"])
    ax1.set_title("Equipamentos por aluno: muito assimétrica", fontsize=11)
    ax1.set_xlabel("Equipamentos (computador/tablet) por aluno")
    ax1.set_ylabel("Escolas")
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda v, _: milhar(int(v))))
    ax1.xaxis.set_major_formatter(FuncFormatter(lambda v, _: br(f"{v:.2f}")))
    ax1.text(0.97, 0.92, f"assimetria = {br(f'{assim:.2f}')}\nmediana = {br(f'{x.median():.3f}')}",
             transform=ax1.transAxes, ha="right", va="top", fontsize=10)
    barras = ax2.bar(inv["transformacao"], inv["H_kruskal"], color=PALETA["agua"], width=0.6)
    for b, h in zip(barras, inv["H_kruskal"]):
        ax2.text(b.get_x() + b.get_width() / 2, h * 1.02, milhar(round(h)), ha="center", fontsize=10, fontweight="bold")
    ax2.set_ylim(0, inv["H_kruskal"].max() * 1.18)
    ax2.yaxis.set_major_formatter(FuncFormatter(lambda v, _: milhar(int(v))))
    ax2.set_title("Kruskal-Wallis por região: H idêntico", fontsize=11)
    ax2.set_ylabel("Estatística H")
    ax2.grid(axis="x", visible=False)
    fig.suptitle("G05 — Reescalar muda os números, mas não a ordem das escolas nem o resultado do teste",
                 fontweight="bold", x=0.01, ha="left")
    fig.tight_layout()
    config.salvar_figura(fig, "g05_normalizacao")


def executar() -> None:
    config.garantir_pastas()
    config.estilo_graficos()
    print("Etapa 04 — avaliação da necessidade de normalização")
    base = config.ler_base("escolas_ativas_2024")
    escalas = escalas_e_forma(base)
    inv = invariancia(base)
    config.salvar_tabela(escalas, "normalizacao_escalas")
    config.salvar_tabela(inv, "normalizacao_invariancia")
    g05_normalizacao(base, escalas, inv)
    print(escalas[["variavel", "minimo", "maximo", "assimetria", "p_normalidade_amostra"]].to_string(index=False))
    print(inv.to_string(index=False))
    identico = inv["H_kruskal"].nunique() == 1
    print(f"  H idêntico nas 4 versões: {identico} → normalização não altera os testes por postos")
    config.registrar_log("normalizacao", {
        "variaveis_nao_normais": int((~escalas["normal_a_5pct"]).sum()),
        "h_identico_nas_transformacoes": bool(identico),
        "decisao": "não normalizar: IIE já em 0-100; testes por postos são invariantes a transformações monotônicas",
    })


if __name__ == "__main__":
    executar()
