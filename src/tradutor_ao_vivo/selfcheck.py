"""Autoverificação dos recursos locais, sem interface gráfica.

    python -m tradutor_ao_vivo --check-resources [--output ARQUIVO]
    VoxNexo.exe --check-resources --output resultado.txt

Verifica os recursos por SHA-256, carrega o Whisper do diretório local e traduz uma frase pelo Argos
com o MiniSBD. Não captura áudio e não acessa a rede. O código de saída é 0 em caso de sucesso, 1
para recurso ausente ou adulterado e 2 para erro inesperado. No executável sem console, use
``--output`` para ler o resultado.
"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from pathlib import Path

FLAG = "--check-resources"
SAMPLE_TEXT = "Hello. How are you?"


def parse_arguments(argv: Iterable[str]) -> tuple[bool, str | None]:
    """Devolve ``(ativado, arquivo_de_saida)`` sem falhar diante de argumentos desconhecidos."""
    arguments = list(argv)
    if FLAG not in arguments:
        return False, None
    output = None
    for index, item in enumerate(arguments):
        if item == "--output" and index + 1 < len(arguments):
            output = arguments[index + 1]
        elif item.startswith("--output="):
            output = item.split("=", 1)[1]
    return True, output or None


def run_self_check(output: str | Path | None = None, stream=None) -> int:
    from . import local_resources

    lines: list[str] = []
    code = 0
    try:
        resources = local_resources.prepare_local_resources()
        lines.append("OK  recursos verificados por SHA-256 (Whisper, pacote Argos e MiniSBD)")
        from . import live_translator

        live_translator.load_whisper_model(resources.whisper_dir)
        lines.append("OK  Whisper distil-small.en carregado do diretório local")
        translation = live_translator.get_local_translation()
        translated = translation.translate(SAMPLE_TEXT)
        lines.append(f"OK  tradução local pelo Argos com MiniSBD: {translated}")
    except local_resources.ResourceError as error:
        lines.append(f"FALHA  {error.message}")
        code = 1
    except Exception as error:
        lines.append(f"FALHA  erro inesperado ({type(error).__name__})")
        code = 2
    text = "\n".join(lines) + "\n"
    if output:
        Path(output).write_text(text, encoding="utf-8")
    target = sys.stdout if stream is None else stream
    if target is not None:  # no executável sem console, stdout é None
        try:
            target.write(text)
            target.flush()
        except (OSError, ValueError, UnicodeEncodeError):
            pass
    return code
