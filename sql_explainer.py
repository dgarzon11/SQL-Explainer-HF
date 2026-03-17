#!/usr/bin/env python3
"""SQL Explainer Agent.

Resumen rapido del flujo:
1. Lee los argumentos de linea de comandos, como modelo y timeout.
2. Pide al usuario una query SQL o la recibe por stdin.
3. Usa el modulo compartido para construir el prompt y llamar a Ollama.
4. Envia la query a la API local de Ollama.
5. Recibe la explicacion ya validada desde el modulo compartido.
6. Imprime la explicacion en terminal o muestra un error claro.

Idea principal:
- Es una V1 minima.
- No usa dependencias externas.
- Todo vive en este archivo para que sea facil de leer y modificar.
"""

from __future__ import annotations

import argparse
import sys
from sql_explainer_core import (
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT,
    DEFAULT_URL,
    call_ollama,
)


def read_sql_from_terminal() -> str:
    """Lee SQL desde terminal interactiva o desde stdin.

    Modos soportados:
    - Pegar SQL y terminar con una linea vacia
    - Pegar SQL y terminar con :end
    - Pasar SQL por pipe, por ejemplo: cat query.sql | python3 sql_explainer.py
    """
    if sys.stdin.isatty():
        print("Paste the SQL query below.")
        print("Finish with either:")
        print("- a blank line after the SQL")
        print("- or a line containing only :end")
        print("- or Ctrl-D on macOS/Linux, Ctrl-Z then Enter on Windows\n")

        lines: list[str] = []
        while True:
            try:
                line = input()
            except EOFError:
                break

            if line.strip() == ":end":
                break

            # Una linea vacia cierra la captura solo si ya habia contenido.
            if not line.strip() and lines:
                break

            lines.append(line)

        sql = "\n".join(lines).strip()
    else:
        sql = sys.stdin.read().strip()

    if not sql:
        raise ValueError("No SQL query was provided.")
    return sql
def parse_args() -> argparse.Namespace:
    """Define las opciones CLI para cambiar modelo, URL y timeout sin editar codigo."""
    parser = argparse.ArgumentParser(
        description="Explain a SQL query using a local Ollama model."
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Ollama model name to use. Default: {DEFAULT_MODEL}",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_URL,
        help=f"Ollama generate endpoint. Default: {DEFAULT_URL}",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"Request timeout in seconds. Default: {DEFAULT_TIMEOUT}",
    )
    return parser.parse_args()


def main() -> int:
    """Orquesta el flujo completo del programa."""
    args = parse_args()

    try:
        sql = read_sql_from_terminal()
        explanation = call_ollama(sql, args.model, args.url, args.timeout)
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - keep CLI errors simple for V1.
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print("\nSQL Explainer Agent\n")
    print(explanation)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
