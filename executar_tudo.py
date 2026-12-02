"""
executar_tudo.py — roda o projeto inteiro, na ordem, com um só comando.

    python executar_tudo.py                    # do download até os gráficos
    python executar_tudo.py --somente-analises # pula 01 e 02 e usa a base tratada gerada
                                               # numa execução completa anterior (dados/processados/)

Ao final, confere os números desta execução com os publicados no relatório
(config.REFERENCIA_RELATORIO e config.REFERENCIA_RESULTADOS). Se algum não
bater, o script avisa qual e termina com erro — assim ninguém entrega um
relatório com número diferente do que o código produz.

Os módulos das etapas começam com número (01_obtencao...), o que o "import"
comum do Python não aceita; por isso usamos importlib.import_module.
"""
import argparse
import importlib
import sys
import time

from src import config

ETAPAS = [
    ("src.01_obtencao", "obtenção e importação"),
    ("src.02_tratamento", "tratamento e limpeza"),
    ("src.03_exploratoria", "análise exploratória"),
    ("src.04_normalizacao", "avaliação da normalização"),
    ("src.05_estatistica", "análise estatística e hipóteses"),
]


def conferir() -> int:
    erros = 0
    log = config.ler_log()
    print("\nConferência com o relatório")
    if "principal" in log:
        for (secao, chave), esperado in config.REFERENCIA_RELATORIO.items():
            obtido = log.get(secao, {}).get(chave)
            ok = obtido == esperado
            erros += not ok
            print(f"  [{'ok' if ok else 'DIFERENTE'}] {secao}.{chave}: {obtido} (relatório: {esperado})")
    for (tabela, col_chave, valor_chave, coluna), esperado in config.REFERENCIA_RESULTADOS.items():
        t = config.ler_tabela(tabela)
        obtido = float(t.loc[t[col_chave] == valor_chave, coluna].iloc[0])
        ok = abs(obtido - esperado) < 1e-3
        erros += not ok
        print(f"  [{'ok' if ok else 'DIFERENTE'}] {tabela} / {valor_chave} / {coluna}: {obtido} (relatório: {esperado})")
    return erros


def main() -> None:
    parser = argparse.ArgumentParser(description="Além do Giz — pipeline completo")
    parser.add_argument("--somente-analises", action="store_true",
                        help="pula o download e o tratamento (etapas 01 e 02)")
    args = parser.parse_args()
    etapas = ETAPAS[2:] if args.somente_analises else ETAPAS
    if args.somente_analises and not (config.DIR_PROCESSADOS / "escolas_ativas_2024.parquet").exists():
        sys.exit("Base tratada não encontrada em dados/processados/. Rode sem --somente-analises.")
    inicio = time.time()
    for modulo, nome in etapas:
        print(f"\n{'=' * 70}\n{modulo}  ({nome})\n{'=' * 70}")
        t = time.time()
        importlib.import_module(modulo).executar()
        print(f"  → {time.time() - t:.1f} s")
    erros = conferir()
    print(f"\nTempo total: {time.time() - inicio:.1f} s")
    if erros:
        sys.exit(f"{erros} número(s) diferente(s) do relatório — revise antes de entregar.")
    print("Tudo confere com o relatório.")


if __name__ == "__main__":
    main()
