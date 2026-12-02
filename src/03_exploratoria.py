"""
ETAPA 03 — ANÁLISE EXPLORATÓRIA
(enunciado: "análise exploratória [...] dos dados")

Entrada: dados/processados/escolas_ativas_2024.parquet e o log da limpeza.
Saída:   tabelas descritivas em resultados/tabelas/ e os gráficos
         G01 (qualidade dos dados), G02 (itens de infraestrutura),
         G03 (distribuição do IIE) e G04 (IIE por UF).

Rodar só esta etapa:  python -m src.03_exploratoria
"""
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

from src import config
from src.config import PALETA, br, milhar

DIMS = [f"DIM_{d}" for d in config.DIMENSOES] + ["IIE"]


# ============================================================================
# TABELAS DESCRITIVAS
# descritivas: describe() das variáveis numéricas da análise.
# iie_por_grupo: média e mediana do IIE e das três dimensões para o Brasil e
#   para cada localização, rede, região e oferta técnica — a "foto" que as
#   hipóteses da etapa 05 testam.
# itens_por_grupo: % de escolas com cada item, por localização e por região.
# iie_por_uf: média do IIE por UF, para o mapa da desigualdade (G04).
# ============================================================================
ROTULOS_DESCRIBE = {"count": "N", "mean": "Média", "std": "Desvio-padrão", "min": "Mín",
                    "25%": "Q1 (25%)", "50%": "Mediana", "75%": "Q3 (75%)", "max": "Máx"}


def descritivas(base: pd.DataFrame) -> pd.DataFrame:
    cols = DIMS + ["EQUIP_POR_ALUNO", "QT_MAT_BAS", "QT_DOC_BAS", "QT_SALAS_UTILIZADAS", "DURACAO_ANO_LETIVO_DIAS"]
    return base[cols].describe().T.rename(columns=ROTULOS_DESCRIBE).round(2).reset_index(names="variavel")


def iie_por_grupo(base: pd.DataFrame) -> pd.DataFrame:
    def resumo(df: pd.DataFrame, grupo: str, nome: str) -> dict:
        linha = {"grupo": grupo, "categoria": nome, "escolas": len(df), "pct_escolas": round(len(df) / len(base) * 100, 2)}
        for d in DIMS:
            linha[f"{d.replace('DIM_', '')}_medio"] = round(df[d].mean(), 2)
        linha["IIE_mediana"] = round(df["IIE"].median(), 2)
        return linha
    linhas = [resumo(base, "Brasil", "Brasil")]
    for grupo, coluna in [("Localização", "LOCALIZACAO"), ("Rede", "REDE"), ("Região", "NO_REGIAO")]:
        linhas += [resumo(df, grupo, nome) for nome, df in base.groupby(coluna)]
    linhas += [resumo(df, "Oferta técnica", "Com curso técnico" if k else "Sem curso técnico")
               for k, df in base.groupby("OFERTA_TECNICA")]
    return pd.DataFrame(linhas)


def itens_por_grupo(base: pd.DataFrame, coluna: str) -> pd.DataFrame:
    tab = (base.groupby(coluna)[config.ITENS_INFRA].mean() * 100).T.round(2)
    tab.insert(0, "item", tab.index.map(config.ROTULO_ITEM))
    tab.insert(1, "dimensao", [next(d for d, its in config.DIMENSOES.items() if i in its) for i in tab.index])
    tab["Brasil"] = (base[config.ITENS_INFRA].mean() * 100).round(2)
    return tab.reset_index(names="variavel")


def iie_por_uf(base: pd.DataFrame) -> pd.DataFrame:
    tab = base.groupby(["SG_UF", "NO_REGIAO"]).agg(escolas=("IIE", "size"), IIE_medio=("IIE", "mean"),
                                                   pct_rurais=("TP_LOCALIZACAO", lambda s: (s == 2).mean() * 100))
    return tab.round(2).reset_index().sort_values("IIE_medio", ascending=False)


# ============================================================================
# G01 — QUALIDADE DOS DADOS
# (a) Quantas escolas há em cada situação de funcionamento e que % das 426
#     colunas vem vazia em cada uma: as paralisadas e extintas são quase
#     inteiramente vazias, por isso foram removidas.
# (b) Cada problema encontrado e tratado na etapa 02, com quantas escolas
#     (ou registros) ele atingiu.
# ============================================================================
def g01_qualidade(log: dict) -> None:
    situacao = config.ler_tabela("diagnostico_nulos_por_situacao")
    p = log["principal"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 4.8), gridspec_kw={"width_ratios": [1, 1.25]})

    cores = [PALETA["azul"], PALETA["laranja"], PALETA["vermelho"]]
    ax1.bar(situacao["situacao"], situacao["escolas"], color=cores[:len(situacao)], width=0.6)
    for i, linha in situacao.iterrows():
        ax1.text(i, linha["escolas"] + 3000, f"{milhar(int(linha['escolas']))}\n"
                 f"{br(f'{linha.pct_colunas_nulas:.0f}')}% das colunas vazias",
                 ha="center", fontsize=9)
    ax1.set_ylim(0, situacao["escolas"].max() * 1.32)
    ax1.set_ylabel("escolas")
    ax1.set_title("(a) Situação das escolas e colunas vazias", loc="left")
    ax1.grid(axis="x", visible=False)

    problemas = pd.Series({
        "Escolas paralisadas/extintas (removidas)": p["escolas_inativas_removidas"],
        "Banda larga vazia em escola sem internet (→ 0)": p["banda_larga_vazia_sem_internet_preenchida_0"],
        "Escola ativa sem matrícula informada": p["ativas_sem_matricula_informada"],
        "Código-sentinela 88888 em equipamentos (→ vazio)": p["sentinelas_88888_tratadas"],
        "Matrícula sem docente informado": p["matricula_sem_docente_informado"],
        f"Mais de {config.LIMITE_EQUIP_POR_ALUNO} equipamentos por aluno (→ vazio)": p["equip_por_aluno_implausivel"],
    }).sort_values()
    ax2.barh(problemas.index, problemas.values, color=PALETA["cinza"], height=0.6)
    for y, v in enumerate(problemas.values):
        ax2.text(v * 1.15, y, milhar(int(v)), va="center", fontsize=9.5)
    ax2.set_xscale("log")
    ax2.set_xlim(right=problemas.max() * 6)
    ax2.set_xlabel("registros afetados (escala log)")
    ax2.set_title("(b) Problemas encontrados e tratados", loc="left")
    ax2.tick_params(axis="y", labelsize=9)
    ax2.grid(axis="y", visible=False)
    fig.suptitle(f"G01 — Qualidade dos dados: Censo Escolar {config.ANO} ({milhar(p['linhas_iniciais'])} escolas, "
                 f"{p['colunas_iniciais']} colunas, {br(str(p['pct_nulos_global']))}% de células vazias)",
                 fontweight="bold", x=0.01, y=1.02, ha="left")
    fig.tight_layout()
    config.salvar_figura(fig, "g01_qualidade_dados")


# ============================================================================
# G02 — ITENS DE INFRAESTRUTURA
# % das escolas ativas com cada um dos 14 itens do índice, em barras
# horizontais agrupadas e coloridas pela dimensão.
# ============================================================================
def g02_itens(itens: pd.DataFrame, n_escolas: int) -> None:
    tab = itens.copy()
    tab["ordem"] = tab["dimensao"].map({d: i for i, d in enumerate(config.DIMENSOES)})
    tab = tab.sort_values(["ordem", "Brasil"], ascending=[False, True]).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 6.4))
    ax.barh(tab["item"], tab["Brasil"], color=tab["dimensao"].map(config.CORES_DIMENSAO), height=0.65)
    for y, v in enumerate(tab["Brasil"]):
        ax.text(v + 1, y, br(f"{v:.1f}%"), va="center", fontsize=9)
    ax.legend(handles=[Patch(color=cor, label=config.ROTULO_DIMENSAO[d]) for d, cor in config.CORES_DIMENSAO.items()],
              frameon=False, loc="lower right", title="Dimensão")
    ax.set_xlim(0, 112)
    ax.set_xlabel(f"% das {milhar(n_escolas)} escolas ativas")
    ax.set_title(f"G02 — Itens de infraestrutura nas escolas ativas do Brasil ({config.ANO})", loc="left")
    ax.grid(axis="y", visible=False)
    config.salvar_figura(fig, "g02_itens_infraestrutura")


# ============================================================================
# G03 — DISTRIBUIÇÃO DO IIE
# (a) histograma do IIE com média e mediana; (b) boxplot das três dimensões,
# mostrando que a pedagógica é a mais baixa e a mais espalhada.
# ============================================================================
def g03_distribuicao(base: pd.DataFrame) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.2, 1]})
    ax1.hist(base["IIE"], bins=np.arange(0, 102.5, 2.5), color=PALETA["azul"], edgecolor=PALETA["fundo"])
    for valor, estilo, nome in [(base["IIE"].mean(), "--", "média"), (base["IIE"].median(), ":", "mediana")]:
        ax1.axvline(valor, color=PALETA["tinta"], linestyle=estilo, linewidth=1.3, label=f"{nome} {br(f'{valor:.1f}')}")
    ax1.legend(frameon=False, loc="upper left")
    ax1.set_xlabel("IIE (0 a 100)")
    ax1.set_ylabel("escolas")
    ax1.set_title("(a) Índice de Infraestrutura Escolar", loc="left", fontsize=11)
    dims = [f"DIM_{d}" for d in config.DIMENSOES]
    caixas = ax2.boxplot([base[d] for d in dims], tick_labels=[config.ROTULO_DIMENSAO[d[4:]] for d in dims],
                         patch_artist=True, widths=0.55, showfliers=False,
                         medianprops=dict(color="white", linewidth=2))
    for caixa, d in zip(caixas["boxes"], dims):
        caixa.set_facecolor(config.CORES_DIMENSAO[d[4:]])
    for i, d in enumerate(dims, start=1):
        ax2.text(i, base[d].mean(), "◆", ha="center", va="center", color=PALETA["tinta"], fontsize=9)
    ax2.set_ylabel("% de itens presentes (◆ = média)")
    ax2.set_title("(b) As três dimensões", loc="left", fontsize=11)
    ax2.grid(axis="x", visible=False)
    fig.suptitle(f"G03 — Distribuição da infraestrutura nas {milhar(len(base))} escolas ativas",
                 fontweight="bold", x=0.01, y=1.02, ha="left")
    fig.tight_layout()
    config.salvar_figura(fig, "g03_distribuicao_iie")


# ============================================================================
# G04 — IIE MÉDIO POR UF
# Uma barra por estado, ordenada do maior para o menor IIE e colorida pela
# região: mostra a geografia da desigualdade.
# ============================================================================
def g04_por_uf(uf: pd.DataFrame, media_brasil: float) -> None:
    fig, ax = plt.subplots(figsize=(13, 4.8))
    ax.bar(uf["SG_UF"], uf["IIE_medio"], color=uf["NO_REGIAO"].map(config.CORES_REGIAO), width=0.72)
    ax.axhline(media_brasil, color=PALETA["tinta"], linestyle="--", linewidth=1)
    ax.text(len(uf) - 0.5, media_brasil + 1.5, f"Brasil {br(f'{media_brasil:.1f}')}", ha="right", fontsize=9)
    ax.legend(handles=[Patch(color=config.CORES_REGIAO[r], label=r) for r in config.ORDEM_REGIAO],
              frameon=False, ncol=5, loc="upper right")
    ax.set_ylim(0, 100)
    ax.set_ylabel("IIE médio (0 a 100)")
    ax.set_title("G04 — Índice de Infraestrutura Escolar médio por UF", loc="left", pad=24)
    ax.grid(axis="x", visible=False)
    config.salvar_figura(fig, "g04_iie_por_uf")


# ============================================================================
# EXECUÇÃO
# ============================================================================
def executar() -> None:
    config.garantir_pastas()
    config.estilo_graficos()
    print("Etapa 03 — análise exploratória")
    base = config.ler_base("escolas_ativas_2024")
    config.salvar_tabela(descritivas(base), "descritivas")
    grupos = iie_por_grupo(base)
    config.salvar_tabela(grupos, "iie_por_grupo")
    itens = itens_por_grupo(base, "LOCALIZACAO")
    config.salvar_tabela(itens, "itens_por_localizacao")
    config.salvar_tabela(itens_por_grupo(base, "NO_REGIAO"), "itens_por_regiao")
    uf = iie_por_uf(base)
    config.salvar_tabela(uf, "iie_por_uf")
    escolas_rede_loc = pd.crosstab(base["REDE"], base["LOCALIZACAO"], margins=True, margins_name="Total")
    config.salvar_tabela(escolas_rede_loc, "escolas_por_rede_e_localizacao", index=True)

    g01_qualidade(config.ler_log())
    g02_itens(itens, len(base))
    g03_distribuicao(base)
    g04_por_uf(uf, base["IIE"].mean())
    print(grupos[["grupo", "categoria", "escolas", "IIE_medio"]].to_string(index=False))


if __name__ == "__main__":
    executar()
