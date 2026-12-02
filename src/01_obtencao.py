"""
ETAPA 01 — OBTENÇÃO E IMPORTAÇÃO
Entrada: dados/brutos/microdados_censo_escolar_2024.zip (oficial do INEP, versionado).
Saída:   CSV extraídos, os mesmos dados em Parquet sem limpeza (dados/interim/) e o volume no log_limpeza.json.

Confere o MD5 do CSV principal com o publicado pelo INEP dentro do .zip e usa o
DuckDB para converter o CSV de 208 MB em Parquet sem carregá-lo inteiro na memória.
Rodar só esta etapa: python -m src.01_obtencao
"""
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from src import config


def conferir_md5(csv: Path) -> str:
    md5_txt = config.extrair_do_zip(config.ARQ_MD5).read_text(encoding="latin-1")
    esperado = next(l.split()[0].lower() for l in md5_txt.splitlines() if csv.name.lower() in l.lower())
    md5 = hashlib.md5()
    with open(csv, "rb") as f:
        while bloco := f.read(16 * 1024 ** 2):
            md5.update(bloco)
    if md5.hexdigest() != esperado:
        raise ValueError(f"MD5 de {csv.name} não confere: esperado {esperado}, calculado {md5.hexdigest()}")
    print(f"  [ok] MD5 de {csv.name} confere com o oficial ({esperado})")
    return esperado


def converter_e_medir(csv: Path, parquet: Path) -> dict:
    with duckdb.connect() as con:
        if not parquet.exists():
            con.execute(f"COPY (SELECT * FROM {config.ler_csv_inep(csv)}) TO '{parquet.as_posix()}' "
                        "(FORMAT parquet, COMPRESSION zstd)")
        linhas = con.execute(f"SELECT COUNT(*) FROM '{parquet.as_posix()}'").fetchone()[0]
        colunas = len(con.execute(f"DESCRIBE SELECT * FROM '{parquet.as_posix()}'").fetchall())
    return {"arquivo": csv.name, "linhas": linhas, "colunas": colunas,
            "tamanho_csv_mb": config.tamanho_mb(csv), "tamanho_parquet_mb": config.tamanho_mb(parquet)}


def executar() -> None:
    config.garantir_pastas()
    print(f"Etapa 01 — obtenção e importação\n  origem: {config.URL_CENSO} (acesso em {config.DATA_ACESSO})")
    if not config.ZIP_CENSO.exists():
        sys.exit(f"\nArquivo não encontrado: {config.ZIP_CENSO.relative_to(config.RAIZ)}\n"
                 f"Baixe o .zip oficial em {config.URL_CENSO} e salve-o nessa pasta.")
    principal = config.extrair_do_zip(config.CSV_PRINCIPAL)
    suplemento = config.extrair_do_zip(config.CSV_SUPLEMENTO)
    md5 = conferir_md5(principal)
    volumes = [converter_e_medir(principal, config.PARQUET_PRINCIPAL),
               converter_e_medir(suplemento, config.PARQUET_SUPLEMENTO)]
    print(pd.DataFrame(volumes).to_string(index=False))
    config.registrar_log("obtencao", {"data_execucao_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                      "url": config.URL_CENSO, "data_acesso": config.DATA_ACESSO, "md5": md5,
                                      "tamanho_zip_mb": config.tamanho_mb(config.ZIP_CENSO), "volume": volumes})


if __name__ == "__main__":
    executar()