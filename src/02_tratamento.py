"""
ETAPA 02 — TRATAMENTO
Entrada: os dois Parquet sem limpeza da etapa 01.
Saída:   dados/processados/escolas_ativas_2024.parquet e log_limpeza.json (com o diagnóstico).

  diagnosticar() ... mede vazios, sentinelas e duplicados da base inteira (SQL no DuckDB)
  limpar() ......... escolas ativas, tipos, sentinelas, itens derivados e o índice (IIE)
  cursos_tecnicos() resume o suplemento por escola
Rodar só esta etapa: python -m src.02_tratamento
"""
import duckdb
import pandas as pd

from src import config

MESES = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
         "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}


def diagnosticar() -> dict:
    """Vazios, sentinelas e duplicados da base inteira, em SQL (sem carregar as 426 colunas no pandas)."""
    fonte = f"'{config.PARQUET_PRINCIPAL.as_posix()}'"
    with duckdb.connect() as con:
        cols = [c[0] for c in con.execute(f"DESCRIBE SELECT * FROM {fonte}").fetchall()]
        total = con.execute(f"SELECT COUNT(*) FROM {fonte}").fetchone()[0]
        nulos = con.execute("SELECT " + ", ".join(f'COUNT(*) - COUNT("{c}")' for c in cols) + f" FROM {fonte}").fetchone()
        vazias = " + ".join(f'("{c}" IS NULL)::INT' for c in cols)
        situacao = con.execute(f"SELECT TP_SITUACAO_FUNCIONAMENTO::INT AS codigo, COUNT(*) AS escolas, "
                               f"AVG({vazias}) / {len(cols)} * 100 AS pct_colunas_nulas FROM {fonte} GROUP BY 1 ORDER BY 1").df()
        testes = [(c, cod) for c in cols for pre, cod in [("QT_", config.SENTINELA_QT), ("IN_", config.SENTINELA_IN)]
                  if c.startswith(pre)]
        sentinelas = con.execute("SELECT " + ", ".join(f"COUNT(*) FILTER (WHERE \"{c}\" = '{cod}')" for c, cod in testes)
                                 + f" FROM {fonte}").fetchone()
        duplicados = con.execute(f"SELECT COUNT(*) - COUNT(DISTINCT CO_ENTIDADE) FROM {fonte}").fetchone()[0]
    com_sentinela = [cod for (c, cod), n in zip(testes, sentinelas) if n > 0]
    return {"linhas_iniciais": int(total), "colunas_iniciais": len(cols),
            "pct_nulos_global": round(sum(nulos) / (total * len(cols)) * 100, 2),
            "colunas_mais_de_50pct_nulas": sum(n / total > 0.5 for n in nulos),
            "duplicados_co_entidade": int(duplicados),
            "colunas_qt_com_88888": com_sentinela.count(config.SENTINELA_QT),
            "colunas_in_com_9": com_sentinela.count(config.SENTINELA_IN),
            "situacao_funcionamento": [{"situacao": config.MAPA_SITUACAO[r.codigo], "escolas": int(r.escolas),
                                        "pct_colunas_nulas": round(r.pct_colunas_nulas, 2)} for r in situacao.itertuples()]}


def data_sas(serie: pd.Series) -> pd.Series:
    """'12FEB2024:00:00:00' -> data (mês em inglês trocado pelo número, sem depender do idioma do sistema)."""
    return pd.to_datetime(serie.str[:2] + "/" + serie.str[2:5].map(MESES) + "/" + serie.str[5:9],
                          format="%d/%m/%Y", errors="coerce")


def limpar() -> tuple[pd.DataFrame, dict]:
    cols = ", ".join(f'"{c}"' for c in config.COLS_ID + config.COLS_IN + config.COLS_QT)
    with duckdb.connect() as con:
        df = con.execute(f"SELECT {cols} FROM '{config.PARQUET_PRINCIPAL.as_posix()}'").df()
    numericas = ["TP_SITUACAO_FUNCIONAMENTO", "CO_REGIAO", "CO_UF", "CO_MUNICIPIO", "TP_DEPENDENCIA",
                 "TP_LOCALIZACAO", *config.COLS_IN, *config.COLS_QT]
    df[numericas] = df[numericas].apply(pd.to_numeric, errors="coerce")
    log = {}

    # 1) paralisadas e extintas têm 93% das colunas vazias: entrariam como "sem nada"
    ativas = df["TP_SITUACAO_FUNCIONAMENTO"] == 1
    log["escolas_inativas_removidas"], log["escolas_ativas"] = int((~ativas).sum()), int(ativas.sum())
    df = df[ativas].drop(columns="TP_SITUACAO_FUNCIONAMENTO").reset_index(drop=True)

    # 2) sentinelas: 9 nos indicadores e 88888 nas quantidades de equipamentos viram vazio
    log["sentinelas_9_nas_colunas_usadas"] = int((df[config.COLS_IN] == config.SENTINELA_IN).sum().sum())
    df[config.COLS_IN] = df[config.COLS_IN].mask(df[config.COLS_IN] == config.SENTINELA_IN)
    log["sentinelas_88888_tratadas"] = int((df[config.COLS_EQUIP] == config.SENTINELA_QT).sum().sum())
    df[config.COLS_EQUIP] = df[config.COLS_EQUIP].mask(df[config.COLS_EQUIP] == config.SENTINELA_QT)

    # 3) datas no formato do SAS
    for col in ["DT_ANO_LETIVO_INICIO", "DT_ANO_LETIVO_TERMINO"]:
        df[col] = data_sas(df[col])
    df["DURACAO_ANO_LETIVO_DIAS"] = (df["DT_ANO_LETIVO_TERMINO"] - df["DT_ANO_LETIVO_INICIO"]).dt.days
    log["datas_invalidas_ou_vazias"] = int(df["DURACAO_ANO_LETIVO_DIAS"].isna().sum())
    log["datas_termino_antes_do_inicio"] = int((df["DURACAO_ANO_LETIVO_DIAS"] < 0).sum())

    # 4) banda larga vazia em escola sem internet = "não tem"
    vazio = df["IN_BANDA_LARGA"].isna() & (df["IN_INTERNET"] == 0)
    log["banda_larga_vazia_sem_internet"] = int(vazio.sum())
    df.loc[vazio, "IN_BANDA_LARGA"] = 0

    # 5) itens derivados (ver config.DIMENSOES)
    df["ESGOTO_ADEQUADO"] = df[["IN_ESGOTO_REDE_PUBLICA", "IN_ESGOTO_FOSSA_SEPTICA"]].max(axis=1, skipna=False)
    df["LIXO_ADEQUADO"] = df[["IN_LIXO_SERVICO_COLETA", "IN_LIXO_DESTINO_FINAL_PUBLICO"]].max(axis=1, skipna=False)
    df["ENERGIA_DISPONIVEL"] = 1 - df["IN_ENERGIA_INEXISTENTE"]
    equipamentos = df[config.COLS_EQUIP].sum(axis=1, min_count=3)
    df["EQUIP_ALUNOS"] = (equipamentos > 0).astype(float).where(equipamentos.notna())

    # 6) equipamentos por aluno: vazio sem matrícula informada ou acima de 2 por aluno (implausível)
    sem_matricula = df["QT_MAT_BAS"].isna() | (df["QT_MAT_BAS"] == 0)
    log["ativas_sem_matricula_informada"] = int(sem_matricula.sum())
    log["matricula_sem_docente_informado"] = int((~sem_matricula & ~(df["QT_DOC_BAS"] > 0)).sum())
    por_aluno = equipamentos / df["QT_MAT_BAS"].where(~sem_matricula)
    log["equip_por_aluno_implausivel"] = int((por_aluno > config.LIMITE_EQUIP_POR_ALUNO).sum())
    df["EQUIP_POR_ALUNO"] = por_aluno.mask(por_aluno > config.LIMITE_EQUIP_POR_ALUNO)

    # 7) índice: cada dimensão = % dos itens informados; IIE = média das 3 dimensões
    for dimensao, itens in config.DIMENSOES.items():
        df[f"DIM_{dimensao}"] = df[itens].mean(axis=1) * 100
    df["IIE"] = df[[f"DIM_{d}" for d in config.DIMENSOES]].mean(axis=1)
    log["itens_vazios_restantes"] = {c: int(df[c].isna().sum()) for c in config.ITENS_INFRA if df[c].isna().any()}

    df["REDE"] = df["TP_DEPENDENCIA"].map(config.MAPA_DEPENDENCIA)
    df["LOCALIZACAO"] = df["TP_LOCALIZACAO"].map(config.MAPA_LOCALIZACAO)
    return df, log


def cursos_tecnicos() -> tuple[pd.DataFrame, dict]:
    sup = pd.read_parquet(config.PARQUET_SUPLEMENTO)
    chave = ["CO_ENTIDADE", "CO_CURSO_EDUC_PROFISSIONAL"]
    log = {"linhas_iniciais": len(sup), "colunas_iniciais": sup.shape[1], "duplicados_escola_curso": int(sup.duplicated(chave).sum())}
    sup = sup.drop_duplicates(chave).assign(QT_MAT_CURSO_TEC=lambda d: pd.to_numeric(d["QT_MAT_CURSO_TEC"], errors="coerce"))
    por_escola = sup.groupby("CO_ENTIDADE").agg(N_CURSOS_TEC=("CO_CURSO_EDUC_PROFISSIONAL", "nunique"),
                                                N_AREAS_TEC=("ID_AREA_CURSO_PROFISSIONAL", "nunique"),
                                                MAT_CURSO_TEC=("QT_MAT_CURSO_TEC", "sum")).reset_index()
    log["escolas_com_oferta_tecnica"] = len(por_escola)
    return por_escola, log


def executar() -> None:
    config.garantir_pastas()
    print("Etapa 02 — tratamento")
    diagnostico = diagnosticar()
    escolas, log_principal = limpar()
    tecnicos, log_sup = cursos_tecnicos()
    log_sup["escolas_do_suplemento_fora_das_ativas"] = int((~tecnicos["CO_ENTIDADE"].isin(escolas["CO_ENTIDADE"])).sum())

    # integração: uma linha por escola (validate garante que nenhuma escola se duplica)
    base = escolas.merge(tecnicos, on="CO_ENTIDADE", how="left", validate="one_to_one")
    base["OFERTA_TECNICA"] = base["N_CURSOS_TEC"].notna().astype(int)
    contagens = ["N_CURSOS_TEC", "N_AREAS_TEC", "MAT_CURSO_TEC"]
    base[contagens] = base[contagens].fillna(0).astype("int64")

    config.salvar_base(base, "escolas_ativas_2024")
    config.registrar_log("principal", {**diagnostico, **log_principal, "linhas_finais": len(base), "colunas_finais": base.shape[1]})
    config.registrar_log("suplemento", log_sup)
    print(f"  {config.milhar(diagnostico['linhas_iniciais'])} escolas -> {config.milhar(len(base))} ativas "
          f"({base.shape[1]} colunas); {config.milhar(int(base['OFERTA_TECNICA'].sum()))} com curso técnico")


if __name__ == "__main__":
    executar()