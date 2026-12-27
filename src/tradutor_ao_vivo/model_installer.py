"""Instalação explícita dos modelos locais do VoxNexo.

Este é o ÚNICO módulo do projeto que baixa modelos. Ele só roda quando a pessoa usuária executa
``scripts/install_translation_model.py``. O aplicativo (``app``, ``live_translator``) nunca o
importa, e o uso normal nunca baixa nada.

Todo arquivo obtido (por download ou por cópia de uma pasta de origem) é gravado em um arquivo
temporário, conferido por tamanho e SHA-256 e só então colocado no destino. Arquivo que não confere
é descartado.
"""

from __future__ import annotations

import argparse
import os
import shutil
import tempfile
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path

from . import local_resources as lr

Log = Callable[[str], None]
Obtain = Callable[[Path], None]
Fetch = Callable[[str, Path], None]


class InstallError(Exception):
    """Falha na instalação; a mensagem está em português e não contém caminhos absolutos."""


def https_download(url: str, destination: Path, *, timeout: float = 120.0) -> None:
    """Baixa ``url`` (somente HTTPS) para ``destination``."""
    if not url.lower().startswith("https://"):
        raise InstallError("Somente endereços HTTPS são aceitos para baixar modelos.")
    request = urllib.request.Request(url, headers={"User-Agent": "VoxNexo-model-installer"})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
        with open(destination, "wb") as handle:
            shutil.copyfileobj(response, handle, 1024 * 1024)


def install_file(
    expected: lr.ResourceFile, destination: Path, obtain: Obtain, log: Log = print
) -> bool:
    """Coloca ``destination`` com o conteúdo esperado. Devolve ``True`` se precisou obtê-lo."""
    if destination.is_file() and lr.file_matches(destination, expected):
        log(f"  {expected.name}: já instalado e verificado.")
        return False
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        obtain(temporary)
        if not lr.file_matches(temporary, expected):
            raise InstallError(
                f"O arquivo {expected.name} não passou na verificação SHA-256 e foi descartado."
            )
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    log(f"  {expected.name}: instalado e verificado.")
    return True


def _obtain_from(source: Path) -> Obtain:
    def obtain(temporary: Path) -> None:
        if not source.is_file():
            raise InstallError(f"Arquivo de origem ausente: {source.name}.")
        shutil.copyfile(source, temporary)

    return obtain


def _obtain_from_url(url: str, fetch: Fetch) -> Obtain:
    def obtain(temporary: Path) -> None:
        fetch(url, temporary)

    return obtain


def whisper_url(name: str) -> str:
    return f"https://huggingface.co/{lr.WHISPER_REPO_ID}/resolve/{lr.WHISPER_REVISION}/{name}"


def install_whisper(
    root: Path,
    *,
    fetch: Fetch = https_download,
    source_dir: Path | None = None,
    files: Iterable[lr.ResourceFile] = lr.WHISPER_FILES,
    log: Log = print,
) -> None:
    log(f"Whisper {lr.WHISPER_MODEL_NAME}:")
    target = lr.whisper_model_dir(root)
    for item in files:
        if source_dir is not None:
            obtain = _obtain_from(Path(source_dir) / "whisper" / lr.WHISPER_MODEL_NAME / item.name)
        else:
            obtain = _obtain_from_url(whisper_url(item.name), fetch)
        install_file(item, target / item.name, obtain, log)


def install_minisbd_source(
    root: Path,
    *,
    fetch: Fetch = https_download,
    source_dir: Path | None = None,
    expected: lr.ResourceFile = lr.MINISBD_FILE,
    log: Log = print,
) -> None:
    log("MiniSBD (segmentação de sentenças):")
    if source_dir is not None:
        obtain = _obtain_from(Path(source_dir) / "minisbd" / expected.name)
    else:
        obtain = _obtain_from_url(lr.MINISBD_URL, fetch)
    install_file(expected, lr.minisbd_source_file(root), obtain, log)


def install_argos_package(log: Log = print) -> None:
    """Instala o pacote Argos en→pt pela API do Argos (usa a rede). Não substitui um pacote existente."""
    import argostranslate.package as argos_package

    log("Pacote de tradução do Argos (inglês → português):")
    try:
        lr.locate_argos_packages()
    except lr.ResourceError:
        pass
    else:
        log("  já instalado.")
        return
    log("  atualizando o índice de pacotes do Argos (rede)...")
    argos_package.update_package_index()
    package = next(
        (
            item
            for item in argos_package.get_available_packages()
            if item.from_code == lr.ARGOS_FROM_CODE and item.to_code == lr.ARGOS_TO_CODE
        ),
        None,
    )
    if package is None:
        raise InstallError("O índice do Argos não lista o pacote inglês → português.")
    log("  baixando o pacote (rede)...")
    argos_package.install_from_path(package.download())
    log("  instalado.")


def install_all(
    root: Path | None = None,
    *,
    source_dir: Path | None = None,
    fetch: Fetch = https_download,
    argos_installer: Callable[[Log], None] | None = None,
    portable: bool = False,
    log: Log = print,
) -> lr.LocalResources:
    """Instala o que falta e termina com a mesma verificação usada pelo aplicativo.

    Com ``portable=True``, o pacote do Argos também é instalado dentro da pasta de modelos
    (``argos-packages``), o que permite copiar a pasta inteira para outro computador.
    """
    base = lr.models_root() if root is None else Path(root)
    if portable:
        portable_dir = lr.portable_argos_dir(base)
        portable_dir.mkdir(parents=True, exist_ok=True)
        os.environ[lr.ENV_ARGOS_PACKAGES_DIR] = str(portable_dir)  # antes de importar o Argos
    install_whisper(base, fetch=fetch, source_dir=source_dir, log=log)
    install_minisbd_source(base, fetch=fetch, source_dir=source_dir, log=log)
    if argos_installer is None:
        argos_installer = install_argos_package
    argos_installer(log)
    log("Verificação final (a mesma do aplicativo):")
    resources = lr.prepare_local_resources(base)
    log("  todos os recursos locais conferem.")
    return resources


def check(root: Path | None = None, log: Log = print) -> int:
    """Verifica os recursos locais, sem rede. Devolve o código de saída do processo."""
    try:
        lr.prepare_local_resources(root)
    except lr.ResourceError as error:
        log(f"FALHA: {error.message}")
        return 1
    log("Todos os recursos locais conferem (SHA-256).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Instala e verifica os modelos locais do VoxNexo (a instalação usa a rede)."
    )
    parser.add_argument("--check", action="store_true", help="só verifica, sem usar a rede")
    parser.add_argument(
        "--source",
        type=Path,
        help="pasta com whisper/distil-small.en/ e minisbd/en.onnx para copiar, sem baixar",
    )
    parser.add_argument("--models-dir", type=Path, help="pasta de modelos (padrão automático)")
    parser.add_argument(
        "--portable",
        action="store_true",
        help="instala também o pacote do Argos dentro da pasta de modelos (cópia portátil)",
    )
    args = parser.parse_args(argv)
    root = args.models_dir
    if args.check:
        return check(root)
    try:
        install_all(root, source_dir=args.source, portable=args.portable)
    except (InstallError, lr.ResourceError) as error:
        print(f"FALHA: {getattr(error, 'message', None) or error}")
        return 1
    except OSError as error:
        print(f"FALHA: erro de arquivo ou de rede ({type(error).__name__}).")
        return 1
    return 0
