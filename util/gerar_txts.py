#SCRIPT GERADO POR IA GENERATIVA

"""
Gerador de dados sintéticos para o projeto Sentinela Cybersecurity.

Produz:
  - historico.txt : 2.000.000 de identificadores únicos (formato USR-XXXXXXXX)
  - consultas.txt :   500.000 identificadores, misturando conhecidos
                     (presentes no histórico) e desconhecidos.

Os identificadores são gerados sem repetição, em streaming, sem carregar
tudo em memória ao mesmo tempo.
"""

import argparse
import random
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# Parâmetros padrão (sobrescrevíveis por linha de comando)
# ---------------------------------------------------------------------------
DEFAULT_HISTORICO = 2_000_000
DEFAULT_CONSULTAS = 500_000
DEFAULT_PROP_CONHECIDOS = 0.30   # fração de consultas que estarão no histórico
DEFAULT_SEED = 2025
PREFIXO = "USR-"
N_HEX = 8                        # 8 dígitos hexadecimais após o prefixo


def _identificador_aleatorio(rng: random.Random) -> str:
    """Gera uma string no formato USR-XXXXXXXX (8 dígitos hex maiúsculos)."""
    return f"{PREFIXO}{rng.getrandbits(4 * N_HEX):0{N_HEX}X}"


def gerar_historico(caminho: Path, n: int, rng: random.Random) -> None:
    """Gera n identificadores únicos e grava em `caminho`."""
    vistos: set[str] = set()
    escritos = 0

    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        while escritos < n:
            ident = _identificador_aleatorio(rng)
            if ident in vistos:
                continue
            vistos.add(ident)
            f.write(ident)
            f.write("\n")
            escritos += 1

            if escritos % 250_000 == 0:
                print(f"  historico: {escritos:,}/{n:,}", file=sys.stderr)

    print(f"  historico: {escritos:,} identificadores -> {caminho}", file=sys.stderr)


def gerar_consultas(
    caminho_historico: Path,
    caminho_consultas: Path,
    n_consultas: int,
    prop_conhecidos: float,
    rng: random.Random,
) -> None:
    """
    Gera n_consultas identificadores misturando conhecidos e desconhecidos.
    """
    n_conhecidos = int(n_consultas * prop_conhecidos)
    n_desconhecidos = n_consultas - n_conhecidos
    print(
        f"  consultas: {n_consultas:,} "
        f"({n_conhecidos:,} conhecidos / {n_desconhecidos:,} desconhecidos)",
        file=sys.stderr,
    )

    # --- 1) Descobrir o total de linhas do histórico -----------------------
    total_hist = 0
    with open(caminho_historico, "r", encoding="utf-8") as f:
        for _ in f:
            total_hist += 1
            
    if total_hist < n_conhecidos:
        print(f"\nERRO: O histórico tem apenas {total_hist:,} linhas, mas você pediu {n_conhecidos:,} conhecidos.", file=sys.stderr)
        print(f"Reduza o número de consultas ou a proporção de conhecidos.", file=sys.stderr)
        sys.exit(1)

    # --- 2) Sortear índices e coletar as linhas correspondentes ------------
    indices = set(rng.sample(range(total_hist), n_conhecidos))
    conhecidos: list[str] = []
    with open(caminho_historico, "r", encoding="utf-8") as f:
        for i, linha in enumerate(f):
            if i in indices:
                conhecidos.append(linha.rstrip("\n"))

    # --- 3) Gerar desconhecidos e embaralhar ------------------------------
    conhecidos_set = set(conhecidos)
    desconhecidos: list[str] = []
    while len(desconhecidos) < n_desconhecidos:
        ident = _identificador_aleatorio(rng)
        if ident in conhecidos_set:
            continue
        desconhecidos.append(ident)

    todas = conhecidos + desconhecidos
    rng.shuffle(todas)

    # --- 4) Gravar ---------------------------------------------------------
    with open(caminho_consultas, "w", encoding="utf-8", newline="\n") as f:
        for ident in todas:
            f.write(ident)
            f.write("\n")

    print(f"  consultas: {len(todas):,} identificadores -> {caminho_consultas}", file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Gera historico.txt e consultas.txt para o projeto Sentinela."
    )
    parser.add_argument(
        "--saida", type=Path, default=Path("dados"),
        help="Diretório de saída (padrão: ./dados)",
    )
    parser.add_argument(
        "--n-historico", type=int, default=DEFAULT_HISTORICO,
        help=f"Identificadores no histórico (padrão: {DEFAULT_HISTORICO:,})",
    )
    parser.add_argument(
        "--n-consultas", type=int, default=DEFAULT_CONSULTAS,
        help=f"Identificadores nas consultas (padrão: {DEFAULT_CONSULTAS:,})",
    )
    parser.add_argument(
        "--prop-conhecidos", type=float, default=DEFAULT_PROP_CONHECIDOS,
        help=f"Fração de consultas que estarão no histórico (padrão: {DEFAULT_PROP_CONHECIDOS})",
    )
    parser.add_argument(
        "--seed", type=int, default=DEFAULT_SEED,
        help=f"Semente do gerador (padrão: {DEFAULT_SEED})",
    )
    args = parser.parse_args()

    if not (0.0 <= args.prop_conhecidos <= 1.0):
        parser.error("--prop-conhecidos deve estar em [0, 1]")

    args.saida.mkdir(parents=True, exist_ok=True)
    caminho_hist = args.saida / "historico.txt"
    caminho_cons = args.saida / "consultas.txt"

    rng = random.Random(args.seed)

    print(f"\nGerando dados em: {args.saida.resolve()}", file=sys.stderr)

    t0 = time.perf_counter()
    gerar_historico(caminho_hist, args.n_historico, rng)
    t1 = time.perf_counter()
    print(f"  tempo historico: {t1 - t0:.1f}s", file=sys.stderr)

    gerar_consultas(
        caminho_historico=caminho_hist,
        caminho_consultas=caminho_cons,
        n_consultas=args.n_consultas,
        prop_conhecidos=args.prop_conhecidos,
        rng=rng,
    )
    t2 = time.perf_counter()
    print(f"  tempo consultas: {t2 - t1:.1f}s", file=sys.stderr)
    print(f"\nDados gerados com sucesso em {args.saida.resolve()}!", file=sys.stderr)


if __name__ == "__main__":
    main()