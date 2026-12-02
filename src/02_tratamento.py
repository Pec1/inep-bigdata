"""
ETAPA 02 — TRATAMENTO DOS DADOS
(enunciado: "preparação dos dados, contemplando limpeza e tratamento";
 "a base deverá apresentar problemas reais de qualidade [...] demonstrados")

Entrada: os dois Parquet brutos da etapa 01 (dados/interim/).
Saída:   dados/processados/escolas_ativas_2024.parquet (1 linha por escola ativa,
         com o índice de infraestrutura e a oferta de cursos técnicos),
         tabelas de diagnóstico em resultados/tabelas/ e o log_limpeza.json.

Quatro partes:
  2a. Diagnóstico ...... mede os problemas da base inteira, antes de mexer.
  2b. Base principal ... limpa, converte tipos, trata sentinelas e cria o IIE.
  2c. Suplemento ....... confere e resume os cursos técnicos por escola.
  2d. Integração ....... junta o suplemento à base principal por CO_ENTIDADE.

Rodar só esta etapa:  python -m src.02_tratamento
"""
import duckdb
import pandas as pd

from src import config


def para_numero(serie: pd.Series) -> pd.Series:
    return pd.to_numeric(serie, errors="coerce")


# ============================================================================
# 2a — DIAGNÓSTICO DA BASE INTEIRA (215 mil escolas × 426 colunas)
# Feito em SQL no DuckDB, direto sobre o Parquet, sem carregar tudo no pandas.
#   nulos por coluna ........ COUNT(*) − COUNT(coluna) para as 426 colunas
#   nulos por situação ...... quantas colunas vazias, em média, cada escola
#                             tem, separando ativas, paralisadas e extintas
#   sentinelas .............. quantas colunas QT_* têm o código 88888 e
#                             quantas IN_* (0/1) têm o código 9
# ============================================================================
def diagnosticar_principal() -> dict:
    fonte = f"'{config.PARQUET_PRINCIPAL.as_posix()}'"
    with duckdb.connect() as con:
        colunas = [linha[0] for linha in con.execute(f"DESCRIBE SELECT * FROM {fonte}").fetchall()]
        total = con.execute(f"SELECT COUNT(*) FROM {fonte}").fetchone()[0]
        nulos = con.execute("SELECT " + ", ".join(f'COUNT(*) - COUNT("{c}")' for c in colunas)
                            + f" FROM {fonte}").fetchone()
        soma_nulos = " + ".join(f'("{c}" IS NULL)::INT' for c in colunas)
        por_situacao = con.execute(f"""
            SELECT TP_SITUACAO_FUNCIONAMENTO AS codigo, COUNT(*) AS escolas,
                   AVG({soma_nulos}) AS media_colunas_nulas
            FROM {fonte} GROUP BY 1 ORDER BY 1""").df()
        qt = [c for c in colunas if c.startswith("QT_")]
        ind = [c for c in colunas if c.startswith("IN_")]
        sent_qt = con.execute("SELECT " + ", ".join(f"COUNT(*) FILTER (WHERE \"{c}\" = '{config.SENTINELA_QT}')"
                                                    for c in qt) + f" FROM {fonte}").fetchone()
        sent_in = con.execute("SELECT " + ", ".join(f"COUNT(*) FILTER (WHERE \"{c}\" = '{config.SENTINELA_IN}')"
                                                    for c in ind) + f" FROM {fonte}").fetchone()
        duplicados = con.execute(f"SELECT COUNT(*) - COUNT(DISTINCT CO_ENTIDADE) FROM {fonte}").fetchone()[0]

    tab_nulos = pd.DataFrame({"coluna": colunas, "nulos": nulos})
    tab_nulos["pct_nulos"] = (tab_nulos["nulos"] / total * 100).round(2)
    config.salvar_tabela(tab_nulos.sort_values("nulos", ascending=False), "diagnostico_nulos_por_coluna")

    por_situacao["codigo"] = por_situacao["codigo"].astype(int)
    por_situacao["situacao"] = por_situacao["codigo"].map(config.MAPA_SITUACAO)
    por_situacao["pct_colunas_nulas"] = (por_situacao["media_colunas_nulas"] / len(colunas) * 100).round(2)
    por_situacao["media_colunas_nulas"] = por_situacao["media_colunas_nulas"].round(1)
    config.salvar_tabela(por_situacao, "diagnostico_nulos_por_situacao")

    sentinelas = pd.concat([
        pd.DataFrame({"coluna": qt, "codigo": config.SENTINELA_QT, "ocorrencias": sent_qt}),
        pd.DataFrame({"coluna": ind, "codigo": config.SENTINELA_IN, "ocorrencias": sent_in}),
    ]).query("ocorrencias > 0").sort_values("ocorrencias", ascending=False)
    config.salvar_tabela(sentinelas, "diagnostico_sentinelas")

    return {
        "linhas_iniciais": int(total),
        "colunas_iniciais": len(colunas),
        "pct_nulos_global": round(float(tab_nulos["nulos"].sum() / (total * len(colunas)) * 100), 2),
        "colunas_mais_de_50pct_nulas": int((tab_nulos["pct_nulos"] > 50).sum()),
        "duplicados_co_entidade": int(duplicados),
        "colunas_qt_com_88888": int((sentinelas["codigo"] == config.SENTINELA_QT).sum()),
        "colunas_in_com_9": int((sentinelas["codigo"] == config.SENTINELA_IN).sum()),
        "situacao_funcionamento": dict(zip(por_situacao["situacao"], por_situacao["escolas"].astype(int))),
    }


# ============================================================================
# 2b — LIMPEZA E TRATAMENTO DA BASE PRINCIPAL
#   1) remove escolas PARALISADAS e EXTINTAS: 93% das colunas delas são vazias
#      (o INEP não coleta infraestrutura de escola que não funciona) e elas
#      entrariam como "sem nada", puxando todos os indicadores para baixo;
#   2) mantém só as colunas da pergunta (endereço, telefone e CEP saem);
#   3) converte tipos: códigos e indicadores viram números; as datas vêm no
#      formato legado do SAS ("12FEB2024:00:00:00") e são convertidas
#      trocando o mês em inglês pelo número, sem depender do idioma do sistema;
#   4) sentinela 88888 nas quantidades de equipamentos vira vazio — senão,
#      uma escola com "88.888 computadores" distorceria qualquer média;
#   5) banda larga vem vazia quando a escola não tem internet: aí o vazio
#      significa "não tem", e vira 0;
#   6) itens derivados (ver config.DIMENSOES): esgoto adequado (rede pública
#      ou fossa séptica), lixo adequado (coleta ou destino final público),
#      energia disponível e EQUIP_ALUNOS = 1 se a escola tem pelo menos um
#      computador ou tablet para os alunos (vazio se as quantidades eram
#      sentinela);
#   7) EQUIP_POR_ALUNO = equipamentos ÷ matrículas. Fica vazio quando a escola
#      ativa não tem matrícula informada (inconsistência) e quando passa de 2
#      equipamentos por aluno (valor implausível, provavelmente erro de
#      digitação);
#   8) cria as três dimensões e o IIE (0 a 100). Cada dimensão é a média dos
#      itens que a escola informou.
# ============================================================================
MESES = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
         "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}


def converter_data_sas(serie: pd.Series) -> pd.Series:
    texto = serie.str.slice(0, 9)                                  # "12FEB2024"
    numerico = texto.str.slice(0, 2) + "/" + texto.str.slice(2, 5).map(MESES) + "/" + texto.str.slice(5, 9)
    return pd.to_datetime(numerico, format="%d/%m/%Y", errors="coerce")


def tratar_principal() -> tuple[pd.DataFrame, dict]:
    with duckdb.connect() as con:
        cols = ", ".join(f'"{c}"' for c in config.COLS_LEITURA)
        df = con.execute(f"SELECT {cols} FROM '{config.PARQUET_PRINCIPAL.as_posix()}'").df()
    log = {}

    df["TP_SITUACAO_FUNCIONAMENTO"] = para_numero(df["TP_SITUACAO_FUNCIONAMENTO"]).astype("Int64")
    ativas = df["TP_SITUACAO_FUNCIONAMENTO"] == 1
    log["escolas_inativas_removidas"] = int((~ativas).sum())
    df = df[ativas].copy()
    log["escolas_ativas"] = len(df)
    log["colunas_mantidas"] = len(config.COLS_LEITURA)

    for col in ["CO_REGIAO", "CO_UF", "CO_MUNICIPIO", "TP_DEPENDENCIA", "TP_LOCALIZACAO"]:
        df[col] = para_numero(df[col]).astype("int64")
    df[config.COLS_IN_ORIGINAIS] = df[config.COLS_IN_ORIGINAIS].apply(para_numero)
    df[config.COLS_QT] = df[config.COLS_QT].apply(para_numero)
    log["sentinelas_9_nas_colunas_usadas"] = int((df[config.COLS_IN_ORIGINAIS] == config.SENTINELA_IN).sum().sum())
    df[config.COLS_IN_ORIGINAIS] = df[config.COLS_IN_ORIGINAIS].mask(df[config.COLS_IN_ORIGINAIS] == config.SENTINELA_IN)

    for col in ["DT_ANO_LETIVO_INICIO", "DT_ANO_LETIVO_TERMINO"]:
        df[col] = converter_data_sas(df[col])
    duracao = (df["DT_ANO_LETIVO_TERMINO"] - df["DT_ANO_LETIVO_INICIO"]).dt.days
    log["datas_invalidas_ou_vazias"] = int(df[["DT_ANO_LETIVO_INICIO", "DT_ANO_LETIVO_TERMINO"]].isna().any(axis=1).sum())
    log["datas_termino_antes_do_inicio"] = int((duracao < 0).sum())
    df["DURACAO_ANO_LETIVO_DIAS"] = duracao.where(duracao >= 0)

    eh_sentinela = df[config.COLS_EQUIP] == config.SENTINELA_QT
    log["sentinelas_88888_tratadas"] = int(eh_sentinela.sum().sum())
    df[config.COLS_EQUIP] = df[config.COLS_EQUIP].mask(eh_sentinela)

    sem_internet_vazio = df["IN_BANDA_LARGA"].isna() & (df["IN_INTERNET"] == 0)
    log["banda_larga_vazia_sem_internet_preenchida_0"] = int(sem_internet_vazio.sum())
    df.loc[sem_internet_vazio, "IN_BANDA_LARGA"] = 0

    df["ESGOTO_ADEQUADO"] = df[["IN_ESGOTO_REDE_PUBLICA", "IN_ESGOTO_FOSSA_SEPTICA"]].max(axis=1, skipna=False)
    df["LIXO_ADEQUADO"] = df[["IN_LIXO_SERVICO_COLETA", "IN_LIXO_DESTINO_FINAL_PUBLICO"]].max(axis=1, skipna=False)
    df["ENERGIA_DISPONIVEL"] = 1 - df["IN_ENERGIA_INEXISTENTE"]
    equipamentos = df[config.COLS_EQUIP].sum(axis=1, min_count=len(config.COLS_EQUIP))
    df["EQUIP_ALUNOS"] = (equipamentos > 0).astype(float).where(equipamentos.notna())
    sem_matricula = df["QT_MAT_BAS"].isna() | (df["QT_MAT_BAS"] == 0)
    log["ativas_sem_matricula_informada"] = int(sem_matricula.sum())
    log["matricula_sem_docente_informado"] = int((~sem_matricula & (df["QT_DOC_BAS"].isna() | (df["QT_DOC_BAS"] == 0))).sum())
    por_aluno = equipamentos / df["QT_MAT_BAS"].where(~sem_matricula)
    implausivel = por_aluno > config.LIMITE_EQUIP_POR_ALUNO
    log["equip_por_aluno_implausivel"] = int(implausivel.sum())
    df["EQUIP_POR_ALUNO"] = por_aluno.mask(implausivel)

    for dimensao, itens in config.DIMENSOES.items():
        df[f"DIM_{dimensao}"] = df[itens].mean(axis=1) * 100
    df["IIE"] = df[[f"DIM_{d}" for d in config.DIMENSOES]].mean(axis=1)
    log["escolas_sem_iie"] = int(df["IIE"].isna().sum())
    log["itens_vazios_restantes"] = {c: int(df[c].isna().sum()) for c in config.ITENS_INFRA if df[c].isna().any()}

    df["REDE"] = df["TP_DEPENDENCIA"].map(config.MAPA_DEPENDENCIA)
    df["LOCALIZACAO"] = df["TP_LOCALIZACAO"].map(config.MAPA_LOCALIZACAO)
    return df.drop(columns="TP_SITUACAO_FUNCIONAMENTO").reset_index(drop=True), log


# ============================================================================
# 2c — SUPLEMENTO DE CURSOS TÉCNICOS
# Cada linha é uma escola × curso técnico. Conferimos duplicados (mesma
# escola e mesmo curso), escolas que não existem na base principal ("órfãs")
# e escolas do suplemento que não estão ativas. Depois resumimos por escola:
# nº de cursos, nº de áreas (eixos) e total de matrículas técnicas.
# ============================================================================
def tratar_suplemento(ativas: pd.Series) -> tuple[pd.DataFrame, dict]:
    sup = pd.read_parquet(config.PARQUET_SUPLEMENTO)
    log = {"linhas_iniciais": len(sup), "colunas_iniciais": sup.shape[1],
           "duplicados_escola_curso": int(sup.duplicated(["CO_ENTIDADE", "CO_CURSO_EDUC_PROFISSIONAL"]).sum())}
    sup = sup.drop_duplicates(["CO_ENTIDADE", "CO_CURSO_EDUC_PROFISSIONAL"])
    for col in ["ID_AREA_CURSO_PROFISSIONAL", "QT_MAT_CURSO_TEC"]:
        sup[col] = para_numero(sup[col])
    log["matriculas_tecnicas_vazias_ou_negativas"] = int((sup["QT_MAT_CURSO_TEC"].isna() | (sup["QT_MAT_CURSO_TEC"] < 0)).sum())
    por_escola = sup.groupby("CO_ENTIDADE").agg(
        N_CURSOS_TEC=("CO_CURSO_EDUC_PROFISSIONAL", "nunique"),
        N_AREAS_TEC=("ID_AREA_CURSO_PROFISSIONAL", "nunique"),
        MAT_CURSO_TEC=("QT_MAT_CURSO_TEC", "sum"),
    ).reset_index()
    log["escolas_com_oferta_tecnica"] = len(por_escola)
    log["escolas_do_suplemento_fora_das_ativas"] = int((~por_escola["CO_ENTIDADE"].isin(ativas)).sum())
    return por_escola, log


# ============================================================================
# 2d — INTEGRAÇÃO
# Junção à esquerda pela chave CO_ENTIDADE (validate="one_to_one" garante que
# nenhuma escola se duplica). Escola fora do suplemento não oferece curso
# técnico: OFERTA_TECNICA = 0 e as contagens viram 0.
# ============================================================================
def integrar(escolas: pd.DataFrame, tecnicos: pd.DataFrame) -> pd.DataFrame:
    base = escolas.merge(tecnicos, on="CO_ENTIDADE", how="left", validate="one_to_one")
    base["OFERTA_TECNICA"] = base["N_CURSOS_TEC"].notna().astype(int)
    base[["N_CURSOS_TEC", "N_AREAS_TEC", "MAT_CURSO_TEC"]] = (
        base[["N_CURSOS_TEC", "N_AREAS_TEC", "MAT_CURSO_TEC"]].fillna(0).astype("int64"))
    return base


def executar() -> None:
    config.garantir_pastas()
    print("Etapa 02 — tratamento dos dados")
    print("  2a. Diagnóstico da base inteira")
    diagnostico = diagnosticar_principal()
    print("  2b. Limpeza da base principal")
    escolas, log_principal = tratar_principal()
    print("  2c. Suplemento de cursos técnicos")
    tecnicos, log_sup = tratar_suplemento(escolas["CO_ENTIDADE"])
    print("  2d. Integração por CO_ENTIDADE")
    base = integrar(escolas, tecnicos)
    config.salvar_base(base, "escolas_ativas_2024")
    config.registrar_log("principal", {**diagnostico, **log_principal,
                                       "linhas_finais": len(base), "colunas_finais": base.shape[1]})
    config.registrar_log("suplemento", log_sup)
    print(f"      {milhar(diagnostico['linhas_iniciais'])} escolas brutas -> {milhar(len(base))} ativas tratadas "
          f"({base.shape[1]} colunas); {milhar(int(base['OFERTA_TECNICA'].sum()))} com curso técnico")


def milhar(valor: int) -> str:
    return config.milhar(valor)


if __name__ == "__main__":
    executar()
