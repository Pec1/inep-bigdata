"""
executar_tudo.py — roda as cinco etapas na ordem e confere os números com o relatório.

    python executar_tudo.py                     # etapas 01 a 05
    python executar_tudo.py --somente-analises  # só 03 a 05 (precisa de uma execução completa antes)

Os módulos começam com número (01_obtencao...), o que o "import" comum não
aceita; por isso o importlib.
"""
import importlib
import sys
import time

from src import config

ETAPAS = ["src.01_obtencao", "src.02_tratamento", "src.03_exploratoria", "src.04_normalizacao", "src.05_estatistica"]


def conferir() -> int:
    print("\nConferência com o relatório")
    log, erros = config.ler_log(), 0
    obtidos = [(f"{s}.{k}", log.get(s, {}).get(k), v) for (s, k), v in config.REFERENCIA_LOG.items()]
    for (tabela, filtro, coluna), v in config.REFERENCIA_TABELAS.items():
        obtidos.append((f"{tabela}: {filtro}", float(config.ler_tabela(tabela).query(filtro)[coluna].iloc[0]), v))
    for nome, obtido, esperado in obtidos:
        ok = obtido is not None and abs(obtido - esperado) < 1e-3
        erros += not ok
        print(f"  [{'ok' if ok else 'DIFERENTE'}] {nome}: {obtido} (relatório: {esperado})")
    return erros


def main() -> None:
    etapas = ETAPAS[2:] if "--somente-analises" in sys.argv else ETAPAS
    if etapas[0] != ETAPAS[0] and not (config.DIR_PROCESSADOS / "escolas_ativas_2024.parquet").exists():
        sys.exit("Base tratada não encontrada em dados/processados/. Rode sem --somente-analises.")
    inicio = time.time()
    for modulo in etapas:
        print(f"\n{'=' * 60}\n{modulo}\n{'=' * 60}")
        importlib.import_module(modulo).executar()
    erros = conferir()
    print(f"\nTempo total: {time.time() - inicio:.1f} s")
    if erros:
        sys.exit(f"{erros} número(s) diferente(s) do relatório.")
    print("Tudo confere com o relatório.")


if __name__ == "__main__":
    main()