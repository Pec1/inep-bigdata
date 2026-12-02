"""
ETAPA 03 — ANÁLISE EXPLORATÓRIA
Entrada: dados/processados/escolas_ativas_2024.parquet e log_limpeza.json.
Saída:   G01 a G04, cada gráfico com a tabela dos seus números (mesmo nome, .csv).
Rodar só esta etapa: python -m src.03_exploratoria
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from src import config
from src.config import PALETA, br, milhar

DIMS = [f"DIM_{d}" for d in config.DIMENSOES]


def g01_qualidade(log: dict) -> None:
    """Situação das escolas (% de colunas vazias) e problemas tratados na etapa 02."""
    p = log["principal"]
    situacao = pd.DataFrame(p["situacao_funcionamento"])
    problemas = pd.Series({
        "Escolas paralisadas/extintas (removidas)": p["escolas_inativas_removidas"],
        "Banda larga vazia em escola sem internet (→ 0)": p["banda_larga_vazia_sem_internet"],
        "Escola ativa sem matrícula informada": p["ativas_sem_matricula_informada"],
        "Código-sentinela 88888 em equipamentos (→ vazio)": p["sentinelas_88888_tratadas"],
        "Matrícula sem docente informado": p["matricula_sem_docente_informado"],
        "Mais de 2 equipamentos por aluno (→ vazio)": p["equip_por_aluno_implausivel"],
    }).sort_values()
    config.salvar_tabela(pd.concat([
        situacao.rename(columns={"situacao": "descricao", "escolas": "registros"}).assign(parte="situação das escolas"),
        problemas.rename_axis("descricao").reset_index(name="registros").assign(parte="problema tratado")]),
        "g01_qualidade_dados")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 4.8), gridspec_kw={"width_ratios": [1, 1.25]})
    ax1.bar(situacao["situacao"], situacao["escolas"], color=[PALETA["azul"], PALETA["laranja"], PALETA["vermelho"]], width=0.6)
    for i, s in situacao.iterrows():
        ax1.text(i, s.escolas + 3000, f"{milhar(s.escolas)}\n{br(f'{s.pct_colunas_nulas:.0f}')}% das colunas vazias",
                 ha="center", fontsize=9)
    ax1.set(ylim=(0, situacao["escolas"].max() * 1.32), ylabel="escolas")
    ax1.set_title("(a) Situação das escolas e colunas vazias", loc="left")
    ax2.barh(problemas.index, problemas.values, color=PALETA["cinza"], height=0.6)
    for y, v in enumerate(problemas.values):
        ax2.text(v * 1.15, y, milhar(int(v)), va="center", fontsize=9.5)
    ax2.set(xscale="log", xlim=(None, problemas.max() * 6), xlabel="registros afetados (escala log)")
    ax2.set_title("(b) Problemas encontrados e tratados", loc="left")
    ax2.tick_params(axis="y", labelsize=9)
    fig.suptitle(f"G01 — Qualidade dos dados: Censo Escolar {config.ANO} ({milhar(p['linhas_iniciais'])} escolas, "
                 f"{p['colunas_iniciais']} colunas, {br(str(p['pct_nulos_global']))}% de células vazias)",
                 fontweight="bold", x=0.01, y=1.02, ha="left")
    fig.tight_layout()
    config.salvar_figura(fig, "g01_qualidade_dados")


def g02_itens(base: pd.DataFrame) -> None:
    """% das escolas com cada item: Brasil, por localização e por região."""
    pct = lambda df: df[config.ITENS_INFRA].mean() * 100  # noqa: E731
    tab = pd.DataFrame({"Brasil": pct(base),
                        **{k: pct(g) for k, g in base.groupby("LOCALIZACAO")},
                        **{k: pct(g) for k, g in base.groupby("NO_REGIAO")}}).round(2)
    tab.insert(0, "dimensao", [d for d, itens in config.DIMENSOES.items() for _ in itens])
    tab.insert(0, "item", tab.index.map(config.ROTULO_ITEM))
    config.salvar_tabela(tab.reset_index(names="variavel"), "g02_itens_infraestrutura")

    t = tab.iloc[::-1]  # dimensão básica em cima
    fig, ax = plt.subplots(figsize=(10, 6.4))
    ax.barh(t["item"], t["Brasil"], color=t["dimensao"].map(config.CORES_DIMENSAO), height=0.65)
    for y, v in enumerate(t["Brasil"]):
        ax.text(v + 1, y, br(f"{v:.1f}%"), va="center", fontsize=9)
    ax.legend(handles=[Patch(color=c, label=config.ROTULO_DIMENSAO[d]) for d, c in config.CORES_DIMENSAO.items()],
              frameon=False, loc="lower right", title="Dimensão")
    ax.set(xlim=(0, 112), xlabel=f"% das {milhar(len(base))} escolas ativas")
    ax.set_title(f"G02 — Itens de infraestrutura nas escolas ativas do Brasil ({config.ANO})", loc="left")
    config.salvar_figura(fig, "g02_itens_infraestrutura")


def g03_distribuicao(base: pd.DataFrame) -> None:
    """Distribuição do IIE e das dimensões; a tabela traz o índice por grupo de escolas."""
    def resumo(df, grupo, categoria):
        return {"grupo": grupo, "categoria": categoria, "escolas": len(df),
                **{f"{d[4:]}_medio": round(df[d].mean(), 2) for d in DIMS}, "IIE_medio": round(df["IIE"].mean(), 2),
                "IIE_mediana": round(df["IIE"].median(), 2), "IIE_q1": round(df["IIE"].quantile(.25), 2),
                "IIE_q3": round(df["IIE"].quantile(.75), 2)}
    linhas = [resumo(base, "Brasil", "Brasil")]
    for grupo, col in [("Localização", "LOCALIZACAO"), ("Rede", "REDE"), ("Região", "NO_REGIAO")]:
        linhas += [resumo(g, grupo, k) for k, g in base.groupby(col)]
    linhas += [resumo(g, "Oferta técnica", "Com curso técnico" if k else "Sem curso técnico")
               for k, g in base.groupby("OFERTA_TECNICA")]
    config.salvar_tabela(pd.DataFrame(linhas), "g03_distribuicao_iie")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.2, 1]})
    ax1.hist(base["IIE"], bins=np.arange(0, 102.5, 2.5), color=PALETA["azul"], edgecolor=PALETA["fundo"])
    for valor, estilo, nome in [(base["IIE"].mean(), "--", "média"), (base["IIE"].median(), ":", "mediana")]:
        ax1.axvline(valor, color=PALETA["tinta"], linestyle=estilo, label=f"{nome} {br(f'{valor:.1f}')}")
    ax1.legend(frameon=False, loc="upper left")
    ax1.set(xlabel="IIE (0 a 100)", ylabel="escolas")
    ax1.set_title("(a) Índice de Infraestrutura Escolar", loc="left", fontsize=11)
    caixas = ax2.boxplot([base[d] for d in DIMS], tick_labels=[config.ROTULO_DIMENSAO[d[4:]] for d in DIMS],
                         patch_artist=True, widths=0.55, showfliers=False, medianprops={"color": "white", "linewidth": 2})
    for caixa, d in zip(caixas["boxes"], DIMS):
        caixa.set_facecolor(config.CORES_DIMENSAO[d[4:]])
    ax2.plot(range(1, 4), [base[d].mean() for d in DIMS], "D", color=PALETA["tinta"], markersize=5)
    ax2.set_ylabel("% de itens presentes (◆ = média)")
    ax2.set_title("(b) As três dimensões", loc="left", fontsize=11)
    fig.suptitle(f"G03 — Distribuição da infraestrutura nas {milhar(len(base))} escolas ativas",
                 fontweight="bold", x=0.01, y=1.02, ha="left")
    fig.tight_layout()
    config.salvar_figura(fig, "g03_distribuicao_iie")


def g04_por_uf(base: pd.DataFrame) -> None:
    """IIE médio por UF, colorido pela região."""
    uf = (base.groupby(["SG_UF", "NO_REGIAO"])
          .agg(escolas=("IIE", "size"), IIE_medio=("IIE", "mean"), pct_rurais=("TP_LOCALIZACAO", lambda s: (s == 2).mean() * 100))
          .round(2).reset_index().sort_values("IIE_medio", ascending=False))
    config.salvar_tabela(uf, "g04_iie_por_uf")

    fig, ax = plt.subplots(figsize=(13, 4.8))
    ax.bar(uf["SG_UF"], uf["IIE_medio"], color=uf["NO_REGIAO"].map(config.CORES_REGIAO), width=0.72)
    media = base["IIE"].mean()
    ax.axhline(media, color=PALETA["tinta"], linestyle="--", linewidth=1)
    ax.text(len(uf) - 0.5, media + 1.5, f"Brasil {br(f'{media:.1f}')}", ha="right", fontsize=9)
    ax.legend(handles=[Patch(color=config.CORES_REGIAO[r], label=r) for r in config.ORDEM_REGIAO],
              frameon=False, ncol=5, loc="upper right")
    ax.set(ylim=(0, 100), ylabel="IIE médio (0 a 100)")
    ax.set_title("G04 — Índice de Infraestrutura Escolar médio por UF", loc="left", pad=24)
    config.salvar_figura(fig, "g04_iie_por_uf")


def executar() -> None:
    config.estilo_graficos()
    print("Etapa 03 — análise exploratória")
    base = config.ler_base("escolas_ativas_2024")
    g01_qualidade(config.ler_log())
    g02_itens(base)
    g03_distribuicao(base)
    g04_por_uf(base)
    print(config.ler_tabela("g03_distribuicao_iie")[["grupo", "categoria", "escolas", "IIE_medio"]].to_string(index=False))


if __name__ == "__main__":
    executar()