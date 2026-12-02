"""
ETAPA 01 — OBTENÇÃO E IMPORTAÇÃO DOS DADOS
(enunciado: "obtenção e importação da base, com identificação da origem";
 "priorizem arquivos no formato .parquet")

Entrada: link oficial do INEP (config.URL_CENSO).
Saída:   dados/brutos/microdados_censo_escolar_2024.zip, os dois CSV extraídos,
         os mesmos dados em Parquet (dados/interim/) e
         resultados/tabelas/volume_dados.csv.

O que faz:
  1. baixa o .zip oficial por HTTP (pula se já existir em dados/brutos/);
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
import shutil
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from src import config


# ============================================================================
# DOWNLOAD
# Baixa em "streaming": a resposta é copiada para o disco em blocos de 16 MB.
# O arquivo é gravado primeiro como ".part" e só ganha o nome definitivo no
# final — se a conexão cair no meio, não sobra um .zip incompleto que seria
# reaproveitado na próxima execução. Se o site do INEP recusar a conexão,
# basta baixar o .zip pelo navegador e colocá-lo em dados/brutos/.
# ============================================================================
def baixar(url: str, destino: Path) -> None:
    if destino.exists() and destino.stat().st_size > 0:
        print(f"  [ok] {destino.name} já existe ({config.tamanho_mb(destino)} MB) — download pulado")
        return
    print(f"  [baixando] {url}")
    requisicao = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (projeto academico)"})
    temporario = destino.with_name(destino.name + ".part")
    try:
        with urllib.request.urlopen(requisicao) as resposta, open(temporario, "wb") as arquivo:
            shutil.copyfileobj(resposta, arquivo, length=16 * 1024 * 1024)
        temporario.replace(destino)
    finally:
        temporario.unlink(missing_ok=True)
    print(f"  [ok] {destino.name}: {config.tamanho_mb(destino)} MB")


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
    baixar(config.URL_CENSO, config.ZIP_CENSO)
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
                                      "url": config.URL_CENSO, **md5, "volume": volumes})


if __name__ == "__main__":
    executar()
