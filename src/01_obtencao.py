"""
ETAPA 01 — OBTENÇÃO E IMPORTAÇÃO DOS DADOS
(enunciado: "obtenção e importação da base, com identificação da origem";
 "priorizem arquivos no formato .parquet")

Entrada: dados/brutos/microdados_censo_escolar_2024.zip — o arquivo oficial do
         INEP, versionado no repositório (32 MB).
         Origem: config.URL_CENSO (acesso em config.DATA_ACESSO).
Saída:   os dois CSV extraídos, os mesmos dados em Parquet (dados/interim/) e
         resultados/tabelas/volume_dados.csv.

O que faz:
  1. confere se o .zip oficial está em dados/brutos/;
  2. extrai os dois CSV da base e confere o MD5 do principal com o que o
     próprio INEP publica dentro do .zip (garante que o arquivo não veio
     corrompido nem alterado);
  3. converte cada CSV para Parquet SEM nenhuma limpeza (tudo como texto),
     para que as etapas seguintes leiam o formato colunar;
  4. mede o volume que o enunciado pede no relatório e no README.

Por que DuckDB: ele lê o CSV de 208 MB direto do disco, em blocos, e grava o
Parquet sem carregar a tabela inteira na memória RAM.

Rodar só esta etapa:  python -m src.01_obtencao
"""
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from src import config


# ============================================================================
# ARQUIVO DE ORIGEM
# O .zip oficial do INEP fica versionado em dados/brutos/. Se ele não estiver
# lá (por exemplo, num clone feito sem ele), o pipeline para e explica onde
# baixá-lo.
# ============================================================================
def conferir_zip(caminho: Path) -> None:
    if caminho.exists() and caminho.stat().st_size > 0:
        print(f"  [ok] {caminho.name} encontrado ({config.tamanho_mb(caminho)} MB)")
        return
    sys.exit(
        f"\nArquivo não encontrado: {caminho.relative_to(config.RAIZ)}\n"
        f"Baixe o .zip oficial do INEP em {config.URL_CENSO}\n"
        "e salve-o nessa pasta com esse mesmo nome."
    )


# ============================================================================
# CONFERÊNCIA DO MD5
# O INEP publica, dentro do .zip, um arquivo com o hash MD5 de cada CSV.
# Calculamos o MD5 do CSV extraído e comparamos: se forem diferentes, o
# arquivo está corrompido e o pipeline para.
# ============================================================================
def conferir_md5(csv: Path) -> dict:
    try:
        arq_md5 = config.extrair_do_zip(config.ARQ_MD5)
    except FileNotFoundError:
        print("  [aviso] o .zip não traz arquivo de MD5 — conferência pulada")
        return {"md5_conferido": False}
    esperado = next(linha.split()[0].lower() for linha in arq_md5.read_text(encoding="latin-1").splitlines()
                    if csv.name.lower() in linha.lower())
    md5 = hashlib.md5()
    with open(csv, "rb") as f:
        while bloco := f.read(16 * 1024 * 1024):
            md5.update(bloco)
    calculado = md5.hexdigest()
    if calculado != esperado:
        raise ValueError(f"MD5 de {csv.name} não confere: esperado {esperado}, calculado {calculado}")
    print(f"  [ok] MD5 de {csv.name} confere com o oficial ({calculado})")
    return {"md5_conferido": True, "md5": calculado}


# ============================================================================
# CONVERSÃO PARA PARQUET E MEDIÇÃO DO VOLUME
# COPY ... TO grava o Parquet compactado (zstd) direto do CSV. Em seguida,
# contamos linhas e colunas e medimos o tamanho de cada formato.
# ============================================================================
def converter_e_medir(csv: Path, parquet: Path) -> dict:
    with duckdb.connect() as con:
        if not parquet.exists():
            con.execute(f"COPY (SELECT * FROM {config.ler_csv_inep(csv)}) TO '{parquet.as_posix()}' "
                        "(FORMAT parquet, COMPRESSION zstd)")
        n_linhas = con.execute(f"SELECT COUNT(*) FROM '{parquet.as_posix()}'").fetchone()[0]
        n_colunas = len(con.execute(f"DESCRIBE SELECT * FROM '{parquet.as_posix()}'").fetchall())
    return {"arquivo": csv.name, "linhas": n_linhas, "colunas": n_colunas,
            "tamanho_csv_mb": config.tamanho_mb(csv), "tamanho_parquet_mb": config.tamanho_mb(parquet)}


def executar() -> None:
    config.garantir_pastas()
    print("Etapa 01 — obtenção e importação dos dados")
    print(f"  origem: {config.URL_CENSO} (acesso em {config.DATA_ACESSO})")
    conferir_zip(config.ZIP_CENSO)
    principal = config.extrair_do_zip(config.CSV_PRINCIPAL)
    suplemento = config.extrair_do_zip(config.CSV_SUPLEMENTO)
    md5 = conferir_md5(principal)
    volumes = [converter_e_medir(principal, config.PARQUET_PRINCIPAL),
               converter_e_medir(suplemento, config.PARQUET_SUPLEMENTO)]
    tabela = pd.DataFrame(volumes)
    tabela.insert(0, "arquivo_zip", config.ZIP_CENSO.name)
    tabela.insert(1, "tamanho_zip_mb", config.tamanho_mb(config.ZIP_CENSO))
    config.salvar_tabela(tabela, "volume_dados")
    print(tabela.to_string(index=False))
    config.registrar_log("obtencao", {"data_execucao_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                      "url": config.URL_CENSO, "data_acesso": config.DATA_ACESSO,
                                      **md5, "volume": volumes})


if __name__ == "__main__":
    executar()