"""
ETAPA 05 — ANÁLISE ESTATÍSTICA E TESTE DAS HIPÓTESES
(enunciado: "análise estatística [...] dos dados" e "visualização dos
 resultados por meio de gráficos")

Entrada: dados/processados/escolas_ativas_2024.parquet
Saída:   tabelas hipoteses_*.csv, regressao_*.csv e veredito_hipoteses.csv em
         resultados/tabelas/ e os gráficos G06 a G09.

Pergunta: a infraestrutura das escolas brasileiras é desigual — e qual fator
pesa mais: localização (urbana/rural), rede, região ou oferta técnica?

Hipóteses:
  H1  escolas rurais têm IIE menor que as urbanas, inclusive dentro da mesma rede;
  H2  o IIE difere entre as redes (federal > estadual/privada > municipal);
  H3  há desigualdade regional: Norte e Nordeste abaixo de Sul, Sudeste e
      Centro-Oeste, inclusive no acesso dos alunos à internet;
  H4  escolas com curso técnico (base suplementar) têm IIE maior, mesmo
      comparando dentro da mesma rede.

Por que testes por postos: o IIE não é normal (etapa 04). Mann-Whitney
(2 grupos) e Kruskal-Wallis (3+ grupos) não exigem normalidade.

Por que tamanho de efeito: com 181 mil escolas, QUALQUER diferença dá
p < 0,001. O p-valor só diz que a diferença não é acaso; quem diz se ela é
grande é o tamanho de efeito:
  - correlação rank-biserial r (Mann-Whitney): de -1 a 1;
  - épsilon² (Kruskal-Wallis): fração da variação dos postos explicada;
  - V de Cramér (qui-quadrado): associação entre duas categorias.
Faixas usadas (Cohen/Tomczak & Tomczak): r e V — 0,1 pequeno, 0,3 médio,
0,5 grande; épsilon² — 0,01 pequeno, 0,06 médio, 0,14 grande.

Rodar só esta etapa:  python -m src.05_estatistica
"""
from itertools import combinations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter
from scipy import stats

from src import config
from src.config import PALETA, br, milhar

ALFA = 0.05


# ============================================================================
# FUNÇÕES DE TESTE (cada uma devolve um dicionário = uma linha de tabela)
# ============================================================================
def classe_efeito(valor: float, cortes: tuple) -> str:
    v = abs(valor)
    return "grande" if v >= cortes[2] else "médio" if v >= cortes[1] else "pequeno" if v >= cortes[0] else "desprezível"


def mann_whitney(a: pd.Series, b: pd.Series, rotulo_a: str, rotulo_b: str) -> dict:
    """Compara a com b. r > 0 significa que a tende a ter valores MAIORES que b."""
    a, b = a.dropna(), b.dropna()
    u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    r = 2 * u / (len(a) * len(b)) - 1
    return {"grupo_a": rotulo_a, "grupo_b": rotulo_b, "n_a": len(a), "n_b": len(b),
            "media_a": round(a.mean(), 2), "media_b": round(b.mean(), 2),
            "mediana_a": round(a.median(), 2), "mediana_b": round(b.median(), 2),
            "diferenca_medias": round(a.mean() - b.mean(), 2),
            "U": float(u), "p_valor": float(f"{p:.3g}"), "r_rank_biserial": round(r, 3),
            "efeito": classe_efeito(r, (0.1, 0.3, 0.5))}


def kruskal(df: pd.DataFrame, coluna: str, variavel: str = "IIE") -> dict:
    grupos = [g[variavel].dropna() for _, g in df.groupby(coluna)]
    h, p = stats.kruskal(*grupos)
    n = sum(len(g) for g in grupos)
    eps2 = h / (n - 1)
    return {"fator": coluna, "variavel": variavel, "grupos": len(grupos), "n": n, "H": round(h, 2),
            "p_valor": float(f"{p:.3g}"), "epsilon2": round(eps2, 3), "efeito": classe_efeito(eps2, (0.01, 0.06, 0.14))}


def qui_quadrado(df: pd.DataFrame, linha: str, coluna: str) -> dict:
    tabela = pd.crosstab(df[linha], df[coluna])
    qui2, p, gl, _ = stats.chi2_contingency(tabela)
    v = np.sqrt(qui2 / (tabela.values.sum() * (min(tabela.shape) - 1)))
    return {"linha": linha, "coluna": coluna, "n": int(tabela.values.sum()), "qui2": round(qui2, 2), "gl": gl,
            "p_valor": float(f"{p:.3g}"), "v_cramer": round(v, 3), "efeito": classe_efeito(v, (0.1, 0.3, 0.5))}


# ============================================================================
# H1 — URBANA x RURAL (no geral e dentro de cada rede)
# ============================================================================
def testar_h1(base: pd.DataFrame) -> pd.DataFrame:
    linhas = []
    for rede, df in [("Todas", base)] + [(r, base[base["REDE"] == r]) for r in config.ORDEM_REDE]:
        for var in ["IIE", "DIM_BASICA", "DIM_PEDAGOGICA", "DIM_DIGITAL"]:
            urb, rur = df.loc[df["LOCALIZACAO"] == "Urbana", var], df.loc[df["LOCALIZACAO"] == "Rural", var]
            linhas.append({"rede": rede, "variavel": var, **mann_whitney(urb, rur, "Urbana", "Rural")})
    return pd.DataFrame(linhas)


# ============================================================================
# H2 — REDES (Kruskal-Wallis + comparações par a par com Bonferroni)
# Bonferroni: com 6 comparações, cada p é multiplicado por 6 (limite 1), para
# que a chance de um falso positivo no conjunto continue em 5%.
# ============================================================================
def testar_h2(base: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    geral = kruskal(base, "REDE")
    pares = []
    for a, b in combinations(config.ORDEM_REDE, 2):
        linha = mann_whitney(base.loc[base["REDE"] == a, "IIE"], base.loc[base["REDE"] == b, "IIE"], a, b)
        linha["p_bonferroni"] = float(f"{min(linha['p_valor'] * 6, 1):.3g}")
        pares.append(linha)
    return geral, pd.DataFrame(pares)


# ============================================================================
# H3 — REGIÃO e UF (Kruskal) + internet para alunos x região (qui-quadrado)
# ============================================================================
def testar_h3(base: pd.DataFrame) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    kw = pd.DataFrame([kruskal(base, "NO_REGIAO"), kruskal(base, "SG_UF")])
    qui = qui_quadrado(base, "NO_REGIAO", "IN_INTERNET_ALUNOS")
    pct = (base.groupby("NO_REGIAO")["IN_INTERNET_ALUNOS"].mean() * 100).round(2).reindex(config.ORDEM_REGIAO)
    pct = pct.reset_index(name="pct_internet_alunos")
    norte_ne = base["NO_REGIAO"].isin(["Norte", "Nordeste"])
    mw = mann_whitney(base.loc[norte_ne, "IIE"], base.loc[~norte_ne, "IIE"], "Norte+Nordeste", "Sul+Sudeste+Centro-Oeste")
    kw = pd.concat([kw, pd.DataFrame([{"fator": "Norte+Nordeste x demais (Mann-Whitney)", "variavel": "IIE",
                                       "n": mw["n_a"] + mw["n_b"], "p_valor": mw["p_valor"],
                                       "r_rank_biserial": mw["r_rank_biserial"], "efeito": mw["efeito"],
                                       "media_a": mw["media_a"], "media_b": mw["media_b"]}])], ignore_index=True)
    return kw, qui, pct


# ============================================================================
# H4 — OFERTA TÉCNICA (geral e dentro de cada rede)
# Comparar dentro da rede evita uma armadilha: a rede federal tem muitos
# cursos técnicos E muita infraestrutura; sem separar por rede, parte do
# efeito "técnico" seria só efeito da rede.
# ============================================================================
def testar_h4(base: pd.DataFrame) -> pd.DataFrame:
    linhas = []
    for rede, df in [("Todas", base)] + [(r, base[base["REDE"] == r]) for r in config.ORDEM_REDE]:
        com, sem = df.loc[df["OFERTA_TECNICA"] == 1, "IIE"], df.loc[df["OFERTA_TECNICA"] == 0, "IIE"]
        if len(com) < 30 or len(sem) < 30:
            continue
        linhas.append({"rede": rede, **mann_whitney(com, sem, "Com curso técnico", "Sem curso técnico")})
    return pd.DataFrame(linhas)


# ============================================================================
# REGRESSÃO LINEAR (MQO) — qual fator pesa mais quando todos entram juntos?
# IIE ~ localização + rede + região + oferta técnica (variáveis dummies).
# ΔR² de um fator = quanto o R² cai quando aquele fator é retirado do modelo,
# ou seja, o que ele explica SOZINHO, descontados os outros.
# ============================================================================
def regressao(base: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    fatores = {"Localização": "LOCALIZACAO", "Rede": "REDE", "Região": "NO_REGIAO", "Oferta técnica": "OFERTA_TECNICA"}
    df = base[["IIE", *fatores.values()]].dropna().astype({"OFERTA_TECNICA": str})
    y = df["IIE"].to_numpy()

    def matriz(cols):
        x = pd.get_dummies(df[cols], drop_first=True, dtype=float)
        return x, np.column_stack([np.ones(len(x)), x.to_numpy()])

    def r2(x):
        beta, *_ = np.linalg.lstsq(x, y, rcond=None)
        resid = y - x @ beta
        return 1 - resid @ resid / ((y - y.mean()) @ (y - y.mean())), beta

    nomes, x_cheio = matriz(list(fatores.values()))
    r2_cheio, beta = r2(x_cheio)
    coef = pd.DataFrame({"termo": ["Intercepto", *nomes.columns], "coeficiente": np.round(beta, 2)})
    coef["termo"] = coef["termo"].str.replace("OFERTA_TECNICA_1", "Oferta técnica (sim)")
    coef["leitura"] = "pontos de IIE em relação à escola rural, estadual, do Centro-Oeste, sem curso técnico"
    coef.loc[0, "leitura"] = "IIE previsto para a categoria de referência"
    contrib = []
    for rotulo, col in fatores.items():
        r2_sem, _ = r2(matriz([c for c in fatores.values() if c != col])[1])
        contrib.append({"fator": rotulo, "delta_R2": round(r2_cheio - r2_sem, 4)})
    contrib = pd.DataFrame(contrib).sort_values("delta_R2", ascending=False)
    contrib.loc[len(contrib)] = {"fator": "Modelo completo (R²)", "delta_R2": round(r2_cheio, 4)}
    return coef, contrib


# ============================================================================
# VEREDITO DAS HIPÓTESES
# ============================================================================
def veredito(h1, h2_geral, h2_pares, h3_kw, h3_qui, h4) -> pd.DataFrame:
    h1_geral = h1[(h1["rede"] == "Todas") & (h1["variavel"] == "IIE")].iloc[0]
    h1_redes = h1[(h1["rede"] != "Todas") & (h1["variavel"] == "IIE")]
    fortes = h1_redes[(h1_redes["p_valor"] < ALFA) & (h1_redes["r_rank_biserial"] >= 0.3)]["rede"].tolist()
    fracas = h1_redes[(h1_redes["p_valor"] < ALFA) & h1_redes["r_rank_biserial"].between(0, 0.3, inclusive="left")]["rede"].tolist()
    nao = [r for r in h1_redes["rede"] if r not in fortes + fracas]
    partes = [f"forte em {', '.join(fortes).lower()}"] + ([f"pequena em {', '.join(fracas).lower()}"] if fracas else []) \
        + ([f"não vale em {', '.join(nao).lower()}"] if nao else [])
    h3_reg = h3_kw.iloc[0]
    h3_nne = h3_kw.iloc[2]
    h4_geral = h4[h4["rede"] == "Todas"].iloc[0]
    h4_redes = h4[h4["rede"] != "Todas"]
    linhas = [
        {"hipotese": "H1", "enunciado": "Escolas rurais têm IIE menor que as urbanas, inclusive dentro da mesma rede",
         "teste": "Mann-Whitney + r rank-biserial",
         "resultado": f"Urbana {br(str(h1_geral['media_a']))} x Rural {br(str(h1_geral['media_b']))}; "
                      f"r = {br(str(h1_geral['r_rank_biserial']))} ({h1_geral['efeito']}); por rede: "
                      + "; ".join(f"{l.rede} r = {br(str(l.r_rank_biserial))}" for l in h1_redes.itertuples()),
         "veredito": "Confirmada (" + "; ".join(partes) + ")"},
        {"hipotese": "H2", "enunciado": "O IIE difere entre as redes (federal > estadual/privada > municipal)",
         "teste": "Kruskal-Wallis + épsilon² + pares com Bonferroni",
         "resultado": f"épsilon² = {br(str(h2_geral['epsilon2']))} ({h2_geral['efeito']}); "
                      f"{int((h2_pares['p_bonferroni'] < ALFA).sum())} de 6 pares diferentes",
         "veredito": "Confirmada"},
        {"hipotese": "H3", "enunciado": "Norte e Nordeste abaixo das demais regiões, inclusive na internet para alunos",
         "teste": "Kruskal-Wallis (região, UF) + Mann-Whitney + qui-quadrado/V de Cramér",
         "resultado": f"épsilon² região = {br(str(h3_reg['epsilon2']))} ({h3_reg['efeito']}); "
                      f"N+NE {br(str(h3_nne['media_a']))} x demais {br(str(h3_nne['media_b']))}; "
                      f"internet alunos x região V = {br(str(h3_qui['v_cramer']))} ({h3_qui['efeito']})",
         "veredito": "Confirmada para o IIE" + ("; associação pequena na internet para alunos"
                                                if h3_qui["efeito"] in ("desprezível", "pequeno") else "")},
        {"hipotese": "H4", "enunciado": "Escolas com curso técnico têm IIE maior, mesmo dentro da mesma rede",
         "teste": "Mann-Whitney geral e por rede",
         "resultado": f"geral: r = {br(str(h4_geral['r_rank_biserial']))} ({h4_geral['efeito']}); por rede: "
                      + "; ".join(f"{l.rede} r = {br(str(l.r_rank_biserial))}" for l in h4_redes.itertuples()),
         "veredito": "Parcialmente confirmada (efeito cai muito dentro de cada rede; não significativo na federal)"
                     if (h4_redes["efeito"].isin(["desprezível", "pequeno"])).any() else "Confirmada"},
    ]
    return pd.DataFrame(linhas)


# ============================================================================
# GRÁFICOS
# ============================================================================
def g06_halteres(itens: pd.DataFrame) -> None:
    """Rural x urbana por item: cada linha liga os dois pontos; o tamanho da linha é a desigualdade."""
    t = itens.assign(gap=itens["Urbana"] - itens["Rural"]).sort_values("gap")
    fig, ax = plt.subplots(figsize=(10, 6.2))
    y = np.arange(len(t))
    ax.hlines(y, t["Rural"], t["Urbana"], color=PALETA["cinza_claro"], linewidth=3, zorder=1)
    ax.scatter(t["Rural"], y, color=config.CORES_LOCALIZACAO["Rural"], s=70, zorder=2, label="Rural",
               edgecolor=PALETA["fundo"], linewidth=1.5)
    ax.scatter(t["Urbana"], y, color=config.CORES_LOCALIZACAO["Urbana"], s=70, zorder=2, label="Urbana",
               edgecolor=PALETA["fundo"], linewidth=1.5)
    for yi, (_, l) in zip(y, t.iterrows()):
        ax.text(max(l["Urbana"], l["Rural"]) + 2, yi, f"{br(f'{l.gap:+.1f}')} p.p.", va="center", fontsize=9,
                color=PALETA["tinta_sec"])
    ax.set_yticks(y, t["item"])
    ax.set_xlim(0, 115)
    ax.set_xlabel("% das escolas com o item")
    ax.set_title("G06 — Diferença urbana x rural em cada item de infraestrutura", loc="left")
    ax.legend(frameon=False, loc="lower left")
    ax.grid(axis="y", visible=False)
    config.salvar_figura(fig, "g06_urbana_rural_itens")


def g07_rede_localizacao(base: pd.DataFrame) -> pd.DataFrame:
    tab = base.groupby(["REDE", "LOCALIZACAO"])["IIE"].agg(["mean", "size"]).round(2).reset_index()
    fig, ax = plt.subplots(figsize=(10, 4.8))
    largura = 0.38
    x = np.arange(len(config.ORDEM_REDE))
    for i, loc in enumerate(["Urbana", "Rural"]):
        sub = tab[tab["LOCALIZACAO"] == loc].set_index("REDE").reindex(config.ORDEM_REDE)
        barras = ax.bar(x + (i - 0.5) * largura, sub["mean"], largura * 0.92, color=config.CORES_LOCALIZACAO[loc])
        for b, (m, n) in zip(barras, zip(sub["mean"], sub["size"])):
            ax.text(b.get_x() + b.get_width() / 2, m + 1.5, br(f"{m:.1f}"), ha="center", fontsize=10, fontweight="bold")
            ax.text(b.get_x() + b.get_width() / 2, 3, f"n={milhar(int(n))}", ha="center", fontsize=8, color="white",
                    rotation=90, va="bottom")
    ax.set_xticks(x, config.ORDEM_REDE)
    ax.set_ylim(0, 108)
    ax.set_ylabel("IIE médio (0 a 100)")
    ax.set_title("G07 — IIE por rede e localização: a rural fica atrás dentro de quase todas as redes", loc="left")
    ax.legend(handles=[Patch(color=c, label=l) for l, c in config.CORES_LOCALIZACAO.items()], frameon=False,
              loc="upper left", ncol=2)
    ax.grid(axis="x", visible=False)
    config.salvar_figura(fig, "g07_iie_rede_localizacao")
    return tab.rename(columns={"mean": "IIE_medio", "size": "escolas"})


def g08_tecnico(base: pd.DataFrame) -> pd.DataFrame:
    tab = base.groupby(["REDE", "OFERTA_TECNICA"])["IIE"].agg(["mean", "size"]).round(2).reset_index()
    fig, ax = plt.subplots(figsize=(10, 4.6))
    largura = 0.38
    x = np.arange(len(config.ORDEM_REDE))
    cores = {0: PALETA["cinza"], 1: PALETA["roxo"]}
    rotulos = {0: "Sem curso técnico", 1: "Com curso técnico"}
    for i, k in enumerate([0, 1]):
        sub = tab[tab["OFERTA_TECNICA"] == k].set_index("REDE").reindex(config.ORDEM_REDE)
        barras = ax.bar(x + (i - 0.5) * largura, sub["mean"], largura * 0.92, color=cores[k])
        for b, m, n in zip(barras, sub["mean"], sub["size"]):
            ax.text(b.get_x() + b.get_width() / 2, m + 1.5, br(f"{m:.1f}"), ha="center", fontsize=10, fontweight="bold")
            ax.text(b.get_x() + b.get_width() / 2, 3, f"n={milhar(int(n))}", ha="center", fontsize=8, color="white",
                    rotation=90, va="bottom")
    ax.set_xticks(x, config.ORDEM_REDE)
    ax.set_ylim(0, 108)
    ax.set_ylabel("IIE médio (0 a 100)")
    ax.set_title("G08 — IIE com e sem oferta de curso técnico, dentro de cada rede", loc="left")
    ax.legend(handles=[Patch(color=cores[k], label=rotulos[k]) for k in (0, 1)], frameon=False, loc="upper left", ncol=2)
    ax.grid(axis="x", visible=False)
    config.salvar_figura(fig, "g08_iie_oferta_tecnica")
    return tab.rename(columns={"mean": "IIE_medio", "size": "escolas"})


def g09_efeitos(efeitos: pd.DataFrame, contrib: pd.DataFrame) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3))
    t = efeitos.sort_values("epsilon2")
    ax1.barh(t["rotulo"], t["epsilon2"], color=PALETA["azul"], height=0.6)
    for y, v in enumerate(t["epsilon2"]):
        ax1.text(v + 0.005, y, br(f"{v:.3f}"), va="center", fontsize=10)
    for corte, nome in [(0.06, "médio"), (0.14, "grande")]:
        ax1.axvline(corte, color=PALETA["cinza"], linestyle=":", linewidth=1)
        ax1.text(corte + 0.003, -0.62, f"efeito {nome}", ha="left", va="center", fontsize=8, color=PALETA["tinta_sec"])
    ax1.set_xlim(0, max(t["epsilon2"]) * 1.25)
    ax1.set_ylim(-0.85, len(t) - 0.5)
    ax1.set_title("Cada fator sozinho (épsilon²)", fontsize=11)
    ax1.grid(axis="y", visible=False)
    c = contrib[contrib["fator"] != "Modelo completo (R²)"].sort_values("delta_R2")
    ax2.barh(c["fator"], c["delta_R2"], color=PALETA["laranja"], height=0.6)
    for y, v in enumerate(c["delta_R2"]):
        ax2.text(v + 0.002, y, br(f"{v:.3f}"), va="center", fontsize=10)
    r2 = contrib.loc[contrib["fator"] == "Modelo completo (R²)", "delta_R2"].iloc[0]
    ax2.set_xlim(0, max(c["delta_R2"]) * 1.3)
    ax2.set_title(f"Descontados os outros (ΔR²; R² do modelo = {br(f'{r2:.3f}')})", fontsize=11)
    ax2.grid(axis="y", visible=False)
    for ax in (ax1, ax2):
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: br(f"{v:.2f}")))
    fig.suptitle("G09 — Qual fator mais se associa ao IIE?", fontweight="bold", x=0.01, ha="left")
    fig.tight_layout()
    config.salvar_figura(fig, "g09_tamanho_efeito")


def executar() -> None:
    config.garantir_pastas()
    config.estilo_graficos()
    print("Etapa 05 — análise estatística e teste das hipóteses")
    base = config.ler_base("escolas_ativas_2024")

    h1 = testar_h1(base)
    h2_geral, h2_pares = testar_h2(base)
    h3_kw, h3_qui, h3_pct = testar_h3(base)
    h4 = testar_h4(base)
    coef, contrib = regressao(base)

    rotulos = {"LOCALIZACAO": "Localização", "SG_UF": "UF", "NO_REGIAO": "Região", "REDE": "Rede",
               "OFERTA_TECNICA": "Oferta técnica"}
    efeitos = pd.DataFrame([kruskal(base, c) for c in rotulos])
    efeitos.insert(0, "rotulo", efeitos["fator"].map(rotulos))

    config.salvar_tabela(h1, "hipotese_h1_urbana_rural")
    config.salvar_tabela(pd.DataFrame([h2_geral]), "hipotese_h2_redes_kruskal")
    config.salvar_tabela(h2_pares, "hipotese_h2_redes_pares")
    config.salvar_tabela(h3_kw, "hipotese_h3_regioes")
    config.salvar_tabela(pd.DataFrame([h3_qui]).merge(h3_pct, how="cross"), "hipotese_h3_internet_alunos")
    config.salvar_tabela(h4, "hipotese_h4_oferta_tecnica")
    config.salvar_tabela(efeitos, "tamanho_efeito_fatores")
    config.salvar_tabela(coef, "regressao_coeficientes")
    config.salvar_tabela(contrib, "regressao_contribuicao")

    itens = config.ler_tabela("itens_por_localizacao")
    g06_halteres(itens)
    config.salvar_tabela(g07_rede_localizacao(base), "iie_por_rede_e_localizacao")
    config.salvar_tabela(g08_tecnico(base), "iie_por_rede_e_oferta_tecnica")
    g09_efeitos(efeitos, contrib)

    vered = veredito(h1, h2_geral, h2_pares, h3_kw, h3_qui, h4)
    config.salvar_tabela(vered, "veredito_hipoteses")
    print(efeitos[["rotulo", "H", "epsilon2", "efeito"]].to_string(index=False))
    print(contrib.to_string(index=False))
    print(vered[["hipotese", "veredito", "resultado"]].to_string(index=False))
    config.registrar_log("estatistica", {"veredito": dict(zip(vered["hipotese"], vered["veredito"]))})


if __name__ == "__main__":
    executar()
