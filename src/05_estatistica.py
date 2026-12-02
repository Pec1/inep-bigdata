"""
ETAPA 05 — ANÁLISE ESTATÍSTICA E HIPÓTESES
Entrada: dados/processados/escolas_ativas_2024.parquet
Saída:   G06 a G09, cada gráfico com a tabela dos seus números (mesmo nome, .csv).

  H1 rural abaixo da urbana, mesmo dentro da rede ........ G06, G07
  H2 redes diferentes (federal > estadual/privada > municipal)  G09
  H3 Norte e Nordeste abaixo, inclusive em internet p/ alunos . G09
  H4 curso técnico acima, mesmo dentro da rede ............ G08
  Qual fator pesa mais (regressão, ΔR²) .................... G09

O IIE não é normal (etapa 04): testes por postos — Mann-Whitney (2 grupos) e
Kruskal-Wallis (3+). Com 181 mil escolas quase tudo dá p < 0,001, então o que
decide é o tamanho de efeito: r rank-biserial e V de Cramér (0,1 pequeno,
0,3 médio, 0,5 grande) e épsilon² (0,01 pequeno, 0,06 médio, 0,14 grande).
Rodar só esta etapa: python -m src.05_estatistica
"""
from itertools import combinations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from scipy import stats

from src import config
from src.config import PALETA, br, milhar

REDES = ["Todas", *config.ORDEM_REDE]


def classe(valor: float, cortes: tuple) -> str:
    v = abs(valor)
    return "grande" if v >= cortes[2] else "médio" if v >= cortes[1] else "pequeno" if v >= cortes[0] else "desprezível"


def mann_whitney(a: pd.Series, b: pd.Series) -> dict:
    """r > 0: o grupo a tende a ter valores maiores que o b."""
    u, p = stats.mannwhitneyu(a, b)
    r = 2 * u / (len(a) * len(b)) - 1
    return {"n_a": len(a), "n_b": len(b), "media_a": round(a.mean(), 2), "media_b": round(b.mean(), 2),
            "p_valor": float(f"{p:.3g}"), "r_rank_biserial": round(r, 3), "efeito": classe(r, (0.1, 0.3, 0.5))}


def epsilon2(base: pd.DataFrame, fator: str) -> float:
    h = stats.kruskal(*[g["IIE"] for _, g in base.groupby(fator)]).statistic
    return round(h / (len(base) - 1), 3)


def da_rede(base: pd.DataFrame, rede: str) -> pd.DataFrame:
    return base if rede == "Todas" else base[base["REDE"] == rede]


# ---------------------------------------------------------------- H1
def g06_itens_urbana_rural(base: pd.DataFrame) -> None:
    t = (base.groupby("LOCALIZACAO")[config.ITENS_INFRA].mean().T * 100).round(2)
    t = t.assign(item=t.index.map(config.ROTULO_ITEM), diferenca_pp=t["Urbana"] - t["Rural"]).sort_values("diferenca_pp")
    config.salvar_tabela(t[["item", "Urbana", "Rural", "diferenca_pp"]].reset_index(names="variavel"), "g06_urbana_rural_itens")

    fig, ax = plt.subplots(figsize=(10, 6.2))
    y = np.arange(len(t))
    ax.hlines(y, t["Rural"], t["Urbana"], color=PALETA["cinza_claro"], linewidth=3)
    for loc in ["Rural", "Urbana"]:
        ax.scatter(t[loc], y, color=config.CORES_LOCALIZACAO[loc], s=70, zorder=2, label=loc)
    for yi, (u, d) in enumerate(zip(t["Urbana"], t["diferenca_pp"])):
        ax.text(u + 2, yi, f"{br(f'{d:+.1f}')} p.p.", va="center", fontsize=9, color=PALETA["tinta_sec"])
    ax.set_yticks(y, t["item"])
    ax.set(xlim=(0, 115), xlabel="% das escolas com o item")
    ax.set_title("G06 — Diferença urbana x rural em cada item de infraestrutura", loc="left")
    ax.legend(frameon=False, loc="lower left")
    config.salvar_figura(fig, "g06_urbana_rural_itens")


def barras_por_rede(base, coluna, grupos, nome, titulo) -> None:
    """IIE médio por rede, com uma barra para cada grupo (localização ou oferta técnica)."""
    fig, ax = plt.subplots(figsize=(10, 4.8))
    x, largura = np.arange(len(config.ORDEM_REDE)), 0.38
    for i, (valor, rotulo, cor) in enumerate(grupos):
        sub = base[base[coluna] == valor].groupby("REDE")["IIE"].agg(["mean", "size"]).reindex(config.ORDEM_REDE)
        barras = ax.bar(x + (i - 0.5) * largura, sub["mean"], largura * 0.92, color=cor, label=rotulo)
        for b, m, n in zip(barras, sub["mean"], sub["size"]):
            ax.text(b.get_x() + b.get_width() / 2, m + 1.5, br(f"{m:.1f}"), ha="center", fontsize=10, fontweight="bold")
            ax.text(b.get_x() + b.get_width() / 2, 3, f"n={milhar(int(n))}", ha="center", fontsize=8, color="white", rotation=90)
    ax.set_xticks(x, config.ORDEM_REDE)
    ax.set(ylim=(0, 108), ylabel="IIE médio (0 a 100)")
    ax.set_title(titulo, loc="left")
    ax.legend(handles=[Patch(color=c, label=r) for _, r, c in grupos], frameon=False, loc="upper left", ncol=2)
    config.salvar_figura(fig, nome)


def g07_h1_rede_localizacao(base: pd.DataFrame) -> None:
    linhas = []
    for rede in REDES:
        df = da_rede(base, rede)
        for var in ["IIE", "DIM_BASICA", "DIM_PEDAGOGICA", "DIM_DIGITAL"]:
            urb, rur = df.loc[df["LOCALIZACAO"] == "Urbana", var], df.loc[df["LOCALIZACAO"] == "Rural", var]
            linhas.append({"rede": rede, "variavel": var, "grupo_a": "Urbana", "grupo_b": "Rural", **mann_whitney(urb, rur)})
    config.salvar_tabela(pd.DataFrame(linhas), "g07_iie_rede_localizacao")
    barras_por_rede(base, "LOCALIZACAO", [(k, k, c) for k, c in config.CORES_LOCALIZACAO.items()], "g07_iie_rede_localizacao",
                    "G07 — IIE por rede e localização: a rural fica atrás dentro de quase todas as redes")


# ---------------------------------------------------------------- H4
def g08_h4_oferta_tecnica(base: pd.DataFrame) -> None:
    linhas = [{"rede": rede, "grupo_a": "Com curso técnico", "grupo_b": "Sem curso técnico",
               **mann_whitney(df.loc[df["OFERTA_TECNICA"] == 1, "IIE"], df.loc[df["OFERTA_TECNICA"] == 0, "IIE"])}
              for rede in REDES for df in [da_rede(base, rede)]]
    config.salvar_tabela(pd.DataFrame(linhas), "g08_iie_oferta_tecnica")
    barras_por_rede(base, "OFERTA_TECNICA", [(0, "Sem curso técnico", PALETA["cinza"]), (1, "Com curso técnico", PALETA["roxo"])],
                    "g08_iie_oferta_tecnica", "G08 — IIE com e sem oferta de curso técnico, dentro de cada rede")


# ---------------------------------------------------------------- H2, H3 e qual fator pesa mais
def regressao(base: pd.DataFrame, fatores: dict) -> tuple[pd.Series, dict, float]:
    """MQO do IIE com os fatores em dummies. ΔR² = quanto o R² cai sem aquele fator."""
    df = base[["IIE", *fatores.values()]].astype({"OFERTA_TECNICA": str})
    y = df["IIE"].to_numpy()

    def ajustar(cols):
        x = pd.get_dummies(df[cols], drop_first=True, dtype=float)
        beta, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(x)), x]), y, rcond=None)
        resid = y - np.column_stack([np.ones(len(x)), x]) @ beta
        return 1 - resid @ resid / ((y - y.mean()) @ (y - y.mean())), pd.Series(beta, ["Intercepto", *x.columns])

    r2, coef = ajustar(list(fatores.values()))
    delta = {rot: round(r2 - ajustar([c for c in fatores.values() if c != col])[0], 4) for rot, col in fatores.items()}
    return coef.round(2), delta, round(r2, 4)


def g09_fatores(base: pd.DataFrame) -> None:
    fatores = {"Localização": "LOCALIZACAO", "UF": "SG_UF", "Região": "NO_REGIAO", "Rede": "REDE", "Oferta técnica": "OFERTA_TECNICA"}
    linhas = [{"parte": "cada fator sozinho (Kruskal-Wallis)", "item": rot, "medida": "epsilon2", "valor": epsilon2(base, col)}
              for rot, col in fatores.items()]
    for a, b in combinations(config.ORDEM_REDE, 2):  # H2: 6 pares, p corrigido por Bonferroni (× 6)
        mw = mann_whitney(base.loc[base["REDE"] == a, "IIE"], base.loc[base["REDE"] == b, "IIE"])
        linhas.append({"parte": "H2: pares de redes (Mann-Whitney)", "item": f"{a} x {b}", "medida": "r_rank_biserial",
                       "valor": mw["r_rank_biserial"], "p_valor": float(f"{min(mw['p_valor'] * 6, 1):.3g}"),
                       "efeito": mw["efeito"], "detalhe": f"médias {mw['media_a']} x {mw['media_b']}"})
    nne = base["NO_REGIAO"].isin(["Norte", "Nordeste"])
    mw = mann_whitney(base.loc[nne, "IIE"], base.loc[~nne, "IIE"])
    linhas.append({"parte": "H3: Norte+Nordeste x demais (Mann-Whitney)", "item": "Norte+Nordeste x demais",
                   "medida": "r_rank_biserial", "valor": mw["r_rank_biserial"], "p_valor": mw["p_valor"],
                   "efeito": mw["efeito"], "detalhe": f"médias {mw['media_a']} x {mw['media_b']}"})
    tabela = pd.crosstab(base["NO_REGIAO"], base["IN_INTERNET_ALUNOS"])
    qui2, p, _, _ = stats.chi2_contingency(tabela)
    v = round(np.sqrt(qui2 / tabela.values.sum()), 3)  # tabela 5×2: min(linhas, colunas) − 1 = 1
    linhas.append({"parte": "H3: internet para alunos x região (qui-quadrado)", "item": "região",
                   "medida": "v_cramer", "valor": v, "p_valor": float(f"{p:.3g}"), "efeito": classe(v, (0.1, 0.3, 0.5))})
    linhas += [{"parte": "H3: % de escolas com internet para alunos", "item": r, "medida": "pct", "valor": round(x, 2)}
               for r, x in (base.groupby("NO_REGIAO")["IN_INTERNET_ALUNOS"].mean() * 100).items()]
    coef, delta, r2 = regressao(base, {k: v for k, v in fatores.items() if k != "UF"})
    linhas += [{"parte": "regressão: coeficiente (referência: rural, estadual, Centro-Oeste, sem curso técnico)",
                "item": termo, "medida": "pontos de IIE", "valor": c} for termo, c in coef.items()]
    linhas += [{"parte": "regressão: peso próprio de cada fator", "item": rot, "medida": "delta_R2", "valor": d}
               for rot, d in delta.items()]
    linhas.append({"parte": "regressão: peso próprio de cada fator", "item": "Modelo completo", "medida": "R2", "valor": r2})
    tab = pd.DataFrame(linhas)
    config.salvar_tabela(tab, "g09_tamanho_efeito")

    eps = tab[tab["medida"] == "epsilon2"].sort_values("valor")
    dr2 = tab[tab["medida"] == "delta_R2"].sort_values("valor")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3))
    for ax, t, cor in [(ax1, eps, PALETA["azul"]), (ax2, dr2, PALETA["laranja"])]:
        ax.barh(t["item"], t["valor"], color=cor, height=0.6)
        for y, v in enumerate(t["valor"]):
            ax.text(v * 1.02, y, br(f"{v:.3f}"), va="center", fontsize=10)
        ax.set_xlim(0, t["valor"].max() * 1.3)
    for corte, nome in [(0.06, "médio"), (0.14, "grande")]:
        ax1.axvline(corte, color=PALETA["cinza"], linestyle=":", linewidth=1)
        ax1.text(corte + 0.003, -0.6, f"efeito {nome}", fontsize=8, color=PALETA["tinta_sec"])
    ax1.set_title("Cada fator sozinho (épsilon²)", fontsize=11)
    ax2.set_title(f"Descontados os outros (ΔR²; R² do modelo = {br(f'{r2:.3f}')})", fontsize=11)
    fig.suptitle("G09 — Qual fator mais se associa ao IIE?", fontweight="bold", x=0.01, ha="left")
    fig.tight_layout()
    config.salvar_figura(fig, "g09_tamanho_efeito")


def executar() -> None:
    config.estilo_graficos()
    print("Etapa 05 — análise estatística e hipóteses")
    base = config.ler_base("escolas_ativas_2024")
    g06_itens_urbana_rural(base)
    g07_h1_rede_localizacao(base)
    g08_h4_oferta_tecnica(base)
    g09_fatores(base)
    t = config.ler_tabela("g09_tamanho_efeito")
    print(t[t["medida"].isin(["epsilon2", "delta_R2", "R2"])][["item", "medida", "valor"]].to_string(index=False))


if __name__ == "__main__":
    executar()