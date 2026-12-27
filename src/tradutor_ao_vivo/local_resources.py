"""Resolução e verificação dos recursos locais (modelos) do VoxNexo.

Este módulo é o ponto único de configuração dos modelos. Ele nunca acessa a rede e nunca baixa
nada: se um recurso falta ou não confere com o SHA-256 registrado, levanta ``ResourceError`` com
uma mensagem em português. A instalação (que usa a rede, por ação explícita da pessoa usuária)
fica em ``model_installer`` e não é importada pelo aplicativo.

Recursos gerenciados:

* Whisper ``distil-small.en`` (CTranslate2), em um diretório local da pasta de modelos.
* Pacote Argos en→pt, instalado no diretório de dados do Argos.
* Modelo ``en.onnx`` do MiniSBD, dentro do pacote Argos (``<pacote>/minisbd/en.onnx``). Com esse
  arquivo presente, o Argos usa o MiniSBD no lugar do Stanza.

As mensagens de erro citam nomes de arquivos, mas nunca caminhos absolutos.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
import tempfile
from collections.abc import Iterable, Mapping, MutableMapping
from dataclasses import dataclass
from pathlib import Path

ENV_MODELS_DIR = "VOXNEXO_MODELS_DIR"
ENV_ARGOS_PACKAGES_DIR = "ARGOS_PACKAGES_DIR"
ARGOS_PORTABLE_DIR_NAME = "argos-packages"
APP_DIR_NAME = "VoxNexo"

# Variáveis que impedem consultas e downloads de bibliotecas. Devem ser aplicadas ANTES de
# importar argostranslate e faster_whisper, porque são lidas na importação.
OFFLINE_ENVIRONMENT = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "ARGOS_CHUNK_TYPE": "MINISBD",
}

KIND_WHISPER_MISSING = "whisper_ausente"
KIND_WHISPER_INCOMPLETE = "whisper_incompleto"
KIND_WHISPER_CORRUPT = "whisper_corrompido"
KIND_MINISBD_MISSING = "minisbd_ausente"
KIND_MINISBD_CORRUPT = "minisbd_corrompido"
KIND_ARGOS_MISSING = "argos_ausente"
KIND_ARGOS_INCOMPLETE = "argos_incompleto"
KIND_ARGOS_CORRUPT = "argos_corrompido"
KIND_SEGMENTER = "segmentador_invalido"

INSTALL_HINT = (
    "Instale os modelos locais antes de usar o aplicativo (README, seção 'Modelos locais')."
)


class ResourceError(Exception):
    """Recurso local ausente, incompleto, adulterado ou configurado de forma insegura.

    ``message`` está em português e é segura para exibir: não contém caminhos absolutos.
    """

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


@dataclass(frozen=True)
class ResourceFile:
    """Arquivo esperado, com caminho relativo (separador ``/``), tamanho e SHA-256."""

    name: str
    sha256: str
    size: int


# --- Whisper distil-small.en -------------------------------------------------------------------
# Origem: https://huggingface.co/Systran/faster-distil-whisper-small.en na revisão fixada abaixo
# (licença MIT). Só o SHA-256 de model.bin é publicado pelo Hugging Face (lfs.oid); os demais são
# registrados a partir de uma cópia desta revisão e conferidos por tamanho e hash a cada uso.
WHISPER_MODEL_NAME = "distil-small.en"
WHISPER_REPO_ID = "Systran/faster-distil-whisper-small.en"
WHISPER_REVISION = "ef77d90526ccd62cde3808ee70626a01e5cf83e4"
WHISPER_FILES = (
    ResourceFile(
        "config.json",
        "b571ae8022a34c1df50876a65b5f813a5c22e5ee3b87bc0e4db5662dfc9c2c3d",
        2812,
    ),
    ResourceFile(
        "model.bin",
        "1187de3982cdcf962a2fb8f797e429fb4651b875b18fe9ce50b58b52fc9072b7",
        332308257,
    ),
    ResourceFile(
        "preprocessor_config.json",
        "a6a76d28c93edb273669eb9e0b0636a2bddbb1272c3261e47b7ca6dfdbac1b8d",
        339,
    ),
    ResourceFile(
        "tokenizer.json",
        "c9c77688528c0509abbd41873edab16384b8f041531b1d3092ab4d1d83a02a50",
        2405466,
    ),
    ResourceFile(
        "vocabulary.json",
        "4dadfee7c4a871665f65c06037f5f5ec893fb2d7f5eb4cf11063618e31dbe11a",
        825480,
    ),
)

# --- MiniSBD ------------------------------------------------------------------------------------
# Origem: https://github.com/LibreTranslate/MiniSBD/releases/tag/v0.0.1 (código AGPL-3.0). O
# SHA-256 é o digest publicado pelo GitHub para o asset.
MINISBD_URL = "https://github.com/LibreTranslate/MiniSBD/releases/download/v0.0.1/en.onnx"
MINISBD_FILE = ResourceFile(
    "en.onnx",
    "6fa9f3a3b201687bd43e329b2b0736789efc97b37883b5b759b31988dca9f353",
    188043,
)

# --- Pacote Argos en→pt -------------------------------------------------------------------------
# Versão 1.9 (argos-net.com/v1/translate-en_pt-1_9.argosmodel). O índice do Argos não publica
# checksum: os hashes abaixo registram o conteúdo do pacote 1.9 instalado e conferido.
ARGOS_FROM_CODE = "en"
ARGOS_TO_CODE = "pt"
ARGOS_FILES = (
    ResourceFile(
        "metadata.json",
        "329352766986eb1cd03617f099293a587c24d37f13abca854c7693a73f4168b7",
        136,
    ),
    ResourceFile(
        "model/config.json",
        "ed00cd78632a7309dc8c8944bd95cfb07b3a0595d4bcc4dd1725c49c7ba3008c",
        248,
    ),
    ResourceFile(
        "model/model.bin",
        "a68dd89c9d226e09cef948a01ded22bede8858326af89644f1b715efe39e7018",
        80298997,
    ),
    ResourceFile(
        "model/shared_vocabulary.json",
        "889fd971922b90b1c33cb1af1596f873820c04e6ad0277248ac84e86966a8b2d",
        1128373,
    ),
    ResourceFile(
        "sentencepiece.model",
        "7072c1746f72ca1335eadba63288f7fd938f6107ee1f83494babdae3bba47192",
        777548,
    ),
)


# --- Diretórios ---------------------------------------------------------------------------------
def user_data_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Diretório de dados do VoxNexo para a pessoa usuária (sem criar nada)."""
    env = os.environ if environ is None else environ
    base = env.get("LOCALAPPDATA") or env.get("XDG_DATA_HOME")
    if not base:
        base = str(Path.home() / ".local" / "share")
    return Path(base) / APP_DIR_NAME


def models_root(
    environ: Mapping[str, str] | None = None,
    *,
    frozen: bool | None = None,
    executable: str | os.PathLike[str] | None = None,
) -> Path:
    """Pasta raiz dos modelos, resolvida sempre da mesma forma.

    Ordem:
    1. ``VOXNEXO_MODELS_DIR`` (desenvolvimento, testes ou instalação portátil);
    2. executável empacotado: pasta ``models`` ao lado do executável, se existir;
    3. pasta de dados do usuário: ``%LOCALAPPDATA%\\VoxNexo\\models`` no Windows.
    """
    env = os.environ if environ is None else environ
    override = env.get(ENV_MODELS_DIR, "").strip()
    if override:
        return Path(override).expanduser()
    is_frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    if is_frozen:
        exe_path = Path(sys.executable if executable is None else executable)
        portable = exe_path.resolve().parent / "models"
        if portable.is_dir():
            return portable
    return user_data_dir(env) / "models"


def whisper_model_dir(root: Path | None = None) -> Path:
    return (models_root() if root is None else Path(root)) / "whisper" / WHISPER_MODEL_NAME


def minisbd_source_file(root: Path | None = None) -> Path:
    """Cópia verificada de ``en.onnx`` na pasta de modelos (origem da cópia para o pacote Argos)."""
    return (models_root() if root is None else Path(root)) / "minisbd" / MINISBD_FILE.name


def portable_argos_dir(root: Path | None = None) -> Path:
    """Pacotes do Argos junto dos modelos (distribuição portátil)."""
    return (models_root() if root is None else Path(root)) / ARGOS_PORTABLE_DIR_NAME


def minisbd_package_dir(package_path: Path) -> Path:
    return Path(package_path) / "minisbd"


def apply_offline_environment(environ: MutableMapping[str, str] | None = None) -> dict[str, str]:
    """Aplica as variáveis que bloqueiam downloads. Chamar antes de importar Argos e Whisper.

    Se existir ``<pasta de modelos>/argos-packages`` (distribuição portátil) e
    ``ARGOS_PACKAGES_DIR`` não estiver definida, o Argos passa a usar essa pasta.
    """
    target = os.environ if environ is None else environ
    for key, value in OFFLINE_ENVIRONMENT.items():
        target[key] = value
    if not target.get(ENV_ARGOS_PACKAGES_DIR):
        portable = models_root(target) / ARGOS_PORTABLE_DIR_NAME
        if portable.is_dir():
            target[ENV_ARGOS_PACKAGES_DIR] = str(portable)
    return dict(OFFLINE_ENVIRONMENT)


# --- Verificação --------------------------------------------------------------------------------
def sha256_file(path: str | os.PathLike[str], chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def file_matches(path: Path, expected: ResourceFile) -> bool:
    """Confere tamanho e SHA-256 (o tamanho evita calcular o hash de um arquivo claramente errado)."""
    try:
        if path.stat().st_size != expected.size:
            return False
        return sha256_file(path) == expected.sha256
    except OSError:
        return False


def verify_manifest(
    base: Path,
    files: Iterable[ResourceFile],
    *,
    label: str,
    missing_kind: str,
    incomplete_kind: str,
    corrupt_kind: str,
) -> None:
    """Exige que todos os arquivos existam e confiram. Levanta ``ResourceError`` em português."""
    files = tuple(files)
    base = Path(base)
    absent = [item.name for item in files if not (base / item.name).is_file()]
    if len(absent) == len(files):
        raise ResourceError(missing_kind, f"{label} não foi encontrado. {INSTALL_HINT}")
    if absent:
        raise ResourceError(
            incomplete_kind,
            f"{label} está incompleto: faltam {', '.join(absent)}. {INSTALL_HINT}",
        )
    altered = [item.name for item in files if not file_matches(base / item.name, item)]
    if altered:
        raise ResourceError(
            corrupt_kind,
            f"{label} está corrompido ou foi alterado (falha na verificação SHA-256 de "
            f"{', '.join(altered)}). O VoxNexo não usa recursos que não passam na verificação. "
            f"{INSTALL_HINT}",
        )


def verify_whisper_model(
    root: Path | None = None, files: Iterable[ResourceFile] = WHISPER_FILES
) -> Path:
    """Verifica o modelo Whisper local e devolve o diretório a ser passado ao faster-whisper."""
    directory = whisper_model_dir(root)
    verify_manifest(
        directory,
        files,
        label=f"O modelo de reconhecimento de fala (Whisper {WHISPER_MODEL_NAME})",
        missing_kind=KIND_WHISPER_MISSING,
        incomplete_kind=KIND_WHISPER_INCOMPLETE,
        corrupt_kind=KIND_WHISPER_CORRUPT,
    )
    return directory


def locate_argos_packages(
    from_code: str = ARGOS_FROM_CODE,
    to_code: str = ARGOS_TO_CODE,
    installed_packages: Iterable[object] | None = None,
) -> tuple[Path, ...]:
    """Pastas dos pacotes Argos instalados para o par de idiomas. Não instala nada."""
    if installed_packages is None:
        # O Argos fixa a configuração na primeira importação: o ambiente offline vem antes.
        apply_offline_environment()
        import argostranslate.package as argos_package

        installed_packages = argos_package.get_installed_packages()
    found = tuple(
        Path(package.package_path)
        for package in installed_packages
        if package.from_code == from_code and package.to_code == to_code
    )
    if not found:
        raise ResourceError(
            KIND_ARGOS_MISSING,
            "O pacote de tradução do Argos (inglês → português) não está instalado. "
            f"{INSTALL_HINT}",
        )
    return found


def verify_argos_package(package_path: Path, files: Iterable[ResourceFile] = ARGOS_FILES) -> None:
    verify_manifest(
        package_path,
        files,
        label="O pacote de tradução do Argos (inglês → português)",
        missing_kind=KIND_ARGOS_MISSING,
        incomplete_kind=KIND_ARGOS_INCOMPLETE,
        corrupt_kind=KIND_ARGOS_CORRUPT,
    )


def _assert_only_expected_onnx(directory: Path, expected_name: str) -> None:
    """O Argos usa o primeiro ``.onnx`` da pasta; qualquer outro arquivo burlaria a verificação."""
    others = sorted(
        entry.name
        for entry in directory.iterdir()
        if entry.name.endswith(".onnx") and entry.name != expected_name
    )
    if others:
        raise ResourceError(
            KIND_MINISBD_CORRUPT,
            "A pasta do modelo de segmentação (MiniSBD) contém arquivos .onnx inesperados: "
            f"{', '.join(others)}. Remova-os e reinstale os modelos locais. {INSTALL_HINT}",
        )


def ensure_minisbd(
    package_path: Path,
    root: Path | None = None,
    expected: ResourceFile = MINISBD_FILE,
) -> Path:
    """Garante ``<pacote>/minisbd/en.onnx`` verificado e devolve o caminho.

    Se o arquivo já está no pacote, só o verifica (uma cópia adulterada é recusada, não
    substituída). Se falta, copia a partir da pasta de modelos depois de verificar a origem. Nunca
    baixa nada.
    """
    label = f"O modelo de segmentação de sentenças (MiniSBD {expected.name})"
    target_dir = minisbd_package_dir(package_path)
    target = target_dir / expected.name
    if target.is_file():
        if not file_matches(target, expected):
            raise ResourceError(
                KIND_MINISBD_CORRUPT,
                f"{label} está corrompido ou foi alterado (falha na verificação SHA-256). "
                f"O VoxNexo não usa recursos que não passam na verificação. {INSTALL_HINT}",
            )
        _assert_only_expected_onnx(target_dir, expected.name)
        return target

    source = (models_root() if root is None else Path(root)) / "minisbd" / expected.name
    if not source.is_file():
        raise ResourceError(KIND_MINISBD_MISSING, f"{label} não foi encontrado. {INSTALL_HINT}")
    if not file_matches(source, expected):
        raise ResourceError(
            KIND_MINISBD_CORRUPT,
            f"{label} está corrompido ou foi alterado (falha na verificação SHA-256 da cópia "
            f"local). {INSTALL_HINT}",
        )
    temporary: Path | None = None
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target_dir, suffix=".tmp", delete=False) as handle:
            temporary = Path(handle.name)
        shutil.copyfile(source, temporary)
        if not file_matches(temporary, expected):
            raise ResourceError(
                KIND_MINISBD_CORRUPT,
                f"{label} não passou na verificação SHA-256 depois da cópia. {INSTALL_HINT}",
            )
        os.replace(temporary, target)
        temporary = None
    except OSError as error:
        raise ResourceError(
            KIND_MINISBD_MISSING,
            f"Não foi possível colocar {label} no pacote de tradução ({type(error).__name__}). "
            f"{INSTALL_HINT}",
        ) from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    _assert_only_expected_onnx(target_dir, expected.name)
    return target


@dataclass(frozen=True)
class LocalResources:
    whisper_dir: Path
    argos_packages: tuple[Path, ...]
    minisbd_files: tuple[Path, ...]


def prepare_local_resources(
    root: Path | None = None,
    *,
    installed_packages: Iterable[object] | None = None,
    whisper_files: Iterable[ResourceFile] = WHISPER_FILES,
    argos_files: Iterable[ResourceFile] = ARGOS_FILES,
    minisbd_file: ResourceFile = MINISBD_FILE,
) -> LocalResources:
    """Verifica todos os recursos locais, na ordem de uso, sem acessar a rede."""
    base = models_root() if root is None else Path(root)
    whisper_dir = verify_whisper_model(base, whisper_files)
    packages = locate_argos_packages(installed_packages=installed_packages)
    minisbd_files = []
    for package_path in packages:
        verify_argos_package(package_path, argos_files)
        minisbd_files.append(ensure_minisbd(package_path, base, minisbd_file))
    return LocalResources(whisper_dir, packages, tuple(minisbd_files))
