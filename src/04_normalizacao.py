"""
ETAPA 04 — AVALIAÇÃO DA NECESSIDADE DE NORMALIZAÇÃO
Entrada: dados/processados/escolas_ativas_2024.parquet
Saída:   G05 e g05_normalizacao.csv

1. Escala e forma: mín/máx, assimetria e teste de normalidade (numa amostra de
   5.000 escolas: com 181 mil, qualquer teste rejeita a normal por detalhes).
2. Invariância: os testes da etapa 05 usam postos (a ordem dos valores). Log,
   z-score e min-max preservam a ordem, então o Kruskal-Wallis dá o mesmo H.
Decisão: não normalizar — o IIE já está em 0 a 100 e os testes são por postos.
Rodar só esta etapa: python -m src.04_normalizacao
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from src import config
from src.config import PALETA, br, milhar

VARIAVEIS = ["IIE", "DIM_BASICA", "DIM_PEDAGOGICA", "DIM_DIGITAL", "EQUIP_POR_ALUNO", "QT_MAT_BAS", "QT_DOC_BAS"]


def escala_e_forma(base: pd.DataFrame) -> pd.DataFrame:
    amostra = base.sample(config.TAMANHO_AMOSTRA, random_state=config.SEMENTE)
    return pd.DataFrame([{
        "variavel": c, "n": base[c].count(), "minimo": base[c].min(), "maximo": base[c].max(),
        "media": round(base[c].mean(), 3), "mediana": round(base[c].median(), 3), "desvio_padrao": round(base[c].std(), 3),
        "assimetria": round(stats.skew(base[c].dropna()), 2),
        "p_normalidade_amostra": float(f"{stats.normaltest(amostra[c].dropna()).pvalue:.3g}"),
    } for c in VARIAVEIS])


def invariancia(base: pd.DataFrame) -> pd.DataFrame:
    df = base[["NO_REGIAO", "EQUIP_POR_ALUNO"]].dropna()
    x = df["EQUIP_POR_ALUNO"]
    versoes = {"bruta": x, "log1p": np.log1p(x), "z-score": (x - x.mean()) / x.std(), "min-max": (x - x.min()) / (x.max() - x.min())}
    return pd.DataFrame([{"transformacao": nome, "n": len(v),
                          "H_kruskal": round(stats.kruskal(*[v[df["NO_REGIAO"] == r] for r in config.ORDEM_REGIAO]).statistic, 4)}
                         for nome, v in versoes.items()])


def executar() -> None:
    config.estilo_graficos()
    print("Etapa 04 — avaliação da normalização")
    base = config.ler_base("escolas_ativas_2024")
    escala, inv = escala_e_forma(base), invariancia(base)
    config.salvar_tabela(pd.concat([escala.assign(parte="escala e forma"), inv.assign(parte="invariância do teste")]),
                         "g05_normalizacao")
    print(escala[["variavel", "minimo", "maximo", "assimetria", "p_normalidade_amostra"]].to_string(index=False))
    print(inv.to_string(index=False))

    x = base["EQUIP_POR_ALUNO"].dropna()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3), gridspec_kw={"width_ratios": [1.15, 1]})
    ax1.hist(x, bins=60, color=PALETA["azul"])
    ax1.text(0.97, 0.92, f"assimetria = {br(f'{stats.skew(x):.2f}')}\nmediana = {br(f'{x.median():.3f}')}",
             transform=ax1.transAxes, ha="right", va="top", fontsize=10)
    ax1.set(xlabel="Equipamentos (computador/tablet) por aluno", ylabel="Escolas")
    ax1.set_title("Equipamentos por aluno: muito assimétrica", fontsize=11)
    barras = ax2.bar(inv["transformacao"], inv["H_kruskal"], color=PALETA["agua"], width=0.6)
    for b, h in zip(barras, inv["H_kruskal"]):
        ax2.text(b.get_x() + b.get_width() / 2, h * 1.02, milhar(round(h)), ha="center", fontsize=10, fontweight="bold")
    ax2.set(ylim=(0, inv["H_kruskal"].max() * 1.18), ylabel="Estatística H")
    ax2.set_title("Kruskal-Wallis por região: H idêntico", fontsize=11)
    fig.suptitle("G05 — Reescalar muda os números, mas não a ordem das escolas nem o resultado do teste",
                 fontweight="bold", x=0.01, ha="left")
    fig.tight_layout()
    config.salvar_figura(fig, "g05_normalizacao")


if __name__ == "__main__":
    executar()