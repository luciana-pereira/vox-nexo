import hashlib
import re
import socket
import urllib.request
from pathlib import Path

import pytest

from tradutor_ao_vivo import local_resources as lr

WHISPER_CONTENTS = {
    "config.json": b"{}",
    "model.bin": b"fake-model-bytes" * 8,
    "preprocessor_config.json": b'{"x": 1}',
    "tokenizer.json": b"tokenizer",
    "vocabulary.json": b"vocabulary",
}
ARGOS_CONTENTS = {
    "metadata.json": b"{}",
    "model/config.json": b"{}",
    "model/model.bin": b"argos-model" * 5,
    "model/shared_vocabulary.json": b"[]",
    "sentencepiece.model": b"sp",
}
ONNX_BYTES = b"fake-onnx-model"


class FakePackage:
    def __init__(self, from_code, to_code, package_path):
        self.from_code = from_code
        self.to_code = to_code
        self.package_path = package_path


def build_files(base, contents):
    manifest = []
    for name, data in contents.items():
        target = Path(base) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest.append(lr.ResourceFile(name, hashlib.sha256(data).hexdigest(), len(data)))
    return tuple(manifest)


def onnx_resource():
    return lr.ResourceFile("en.onnx", hashlib.sha256(ONNX_BYTES).hexdigest(), len(ONNX_BYTES))


@pytest.fixture
def whisper_setup(tmp_path):
    root = tmp_path / "models"
    manifest = build_files(root / "whisper" / lr.WHISPER_MODEL_NAME, WHISPER_CONTENTS)
    return root, manifest


@pytest.fixture
def no_network(monkeypatch):
    calls = []

    def blocked(*args, **kwargs):
        calls.append(args)
        raise AssertionError("acesso à rede inesperado")

    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(urllib.request, "urlopen", blocked)
    monkeypatch.setattr(urllib.request, "urlretrieve", blocked)
    return calls


def assert_message_is_safe(error, tmp_path):
    message = error.message
    assert str(tmp_path) not in message
    assert not re.search(r"[A-Za-z]:\\", message)
    assert "/home/" not in message and "/tmp/" not in message
    assert str(error) == message


# --- Manifesto ----------------------------------------------------------------------------------
def test_manifest_entries_are_well_formed():
    entries = lr.WHISPER_FILES + lr.ARGOS_FILES + (lr.MINISBD_FILE,)
    for entry in entries:
        assert re.fullmatch(r"[0-9a-f]{64}", entry.sha256)
        assert entry.size > 0
        assert not entry.name.startswith("/") and ".." not in entry.name
    assert len({entry.name for entry in lr.WHISPER_FILES}) == len(lr.WHISPER_FILES)
    assert {entry.name for entry in lr.WHISPER_FILES} == {
        "config.json",
        "model.bin",
        "preprocessor_config.json",
        "tokenizer.json",
        "vocabulary.json",
    }


def test_published_hashes_are_pinned():
    model_bin = next(entry for entry in lr.WHISPER_FILES if entry.name == "model.bin")
    assert model_bin.sha256 == "1187de3982cdcf962a2fb8f797e429fb4651b875b18fe9ce50b58b52fc9072b7"
    assert lr.MINISBD_FILE.sha256 == (
        "6fa9f3a3b201687bd43e329b2b0736789efc97b37883b5b759b31988dca9f353"
    )
    assert lr.WHISPER_REVISION == "ef77d90526ccd62cde3808ee70626a01e5cf83e4"


def test_sha256_file_matches_hashlib(tmp_path):
    path = tmp_path / "data.bin"
    data = b"abc" * 1_000_000
    path.write_bytes(data)
    assert lr.sha256_file(path) == hashlib.sha256(data).hexdigest()
    assert lr.sha256_file(path, chunk_size=7) == hashlib.sha256(data).hexdigest()


# --- Localização dos recursos (Python, desenvolvimento e executável) -----------------------------
def test_models_root_prefers_explicit_override(tmp_path):
    env = {lr.ENV_MODELS_DIR: str(tmp_path / "custom"), "LOCALAPPDATA": str(tmp_path / "local")}
    assert lr.models_root(env) == tmp_path / "custom"


def test_models_root_defaults_to_user_data_dir(tmp_path):
    env = {"LOCALAPPDATA": str(tmp_path / "local")}
    assert lr.models_root(env, frozen=False) == tmp_path / "local" / "VoxNexo" / "models"


def test_models_root_falls_back_to_xdg_data_home(tmp_path):
    env = {"XDG_DATA_HOME": str(tmp_path / "xdg")}
    assert lr.models_root(env, frozen=False) == tmp_path / "xdg" / "VoxNexo" / "models"


def test_models_root_ignores_blank_override(tmp_path):
    env = {lr.ENV_MODELS_DIR: "   ", "LOCALAPPDATA": str(tmp_path)}
    assert lr.models_root(env, frozen=False) == tmp_path / "VoxNexo" / "models"


def test_frozen_executable_uses_portable_models_folder_when_present(tmp_path):
    (tmp_path / "app" / "models").mkdir(parents=True)
    env = {"LOCALAPPDATA": str(tmp_path / "local")}
    root = lr.models_root(env, frozen=True, executable=tmp_path / "app" / "VoxNexo.exe")
    assert root == (tmp_path / "app" / "models").resolve()


def test_frozen_executable_without_portable_folder_matches_python_resolution(tmp_path):
    (tmp_path / "app").mkdir()
    env = {"LOCALAPPDATA": str(tmp_path / "local")}
    frozen = lr.models_root(env, frozen=True, executable=tmp_path / "app" / "VoxNexo.exe")
    plain = lr.models_root(env, frozen=False)
    assert frozen == plain == tmp_path / "local" / "VoxNexo" / "models"


def test_models_root_reads_frozen_flag_from_sys(monkeypatch, tmp_path):
    (tmp_path / "models").mkdir()
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys.executable", str(tmp_path / "VoxNexo.exe"))
    assert lr.models_root({}) == (tmp_path / "models").resolve()


def test_resource_layout_is_deterministic(tmp_path):
    assert lr.whisper_model_dir(tmp_path) == tmp_path / "whisper" / "distil-small.en"
    assert lr.minisbd_source_file(tmp_path) == tmp_path / "minisbd" / "en.onnx"
    assert lr.minisbd_package_dir(tmp_path / "pkg") == tmp_path / "pkg" / "minisbd"


def test_offline_environment_is_applied_to_given_mapping():
    env = {"ARGOS_CHUNK_TYPE": "STANZA", "HF_HUB_OFFLINE": "0"}
    applied = lr.apply_offline_environment(env)
    assert env["HF_HUB_OFFLINE"] == "1"
    assert env["TRANSFORMERS_OFFLINE"] == "1"
    assert env["ARGOS_CHUNK_TYPE"] == "MINISBD"
    assert applied == lr.OFFLINE_ENVIRONMENT


# --- Whisper ------------------------------------------------------------------------------------
def test_verify_whisper_model_accepts_complete_model(whisper_setup):
    root, manifest = whisper_setup
    assert lr.verify_whisper_model(root, manifest) == lr.whisper_model_dir(root)


def test_whisper_missing_gives_clear_message(tmp_path):
    with pytest.raises(lr.ResourceError) as info:
        lr.verify_whisper_model(tmp_path / "models", lr.WHISPER_FILES)
    assert info.value.kind == lr.KIND_WHISPER_MISSING
    assert "Whisper distil-small.en" in info.value.message
    assert "não foi encontrado" in info.value.message
    assert_message_is_safe(info.value, tmp_path)


def test_whisper_incomplete_lists_missing_files(whisper_setup, tmp_path):
    root, manifest = whisper_setup
    (lr.whisper_model_dir(root) / "tokenizer.json").unlink()
    (lr.whisper_model_dir(root) / "vocabulary.json").unlink()
    with pytest.raises(lr.ResourceError) as info:
        lr.verify_whisper_model(root, manifest)
    assert info.value.kind == lr.KIND_WHISPER_INCOMPLETE
    assert "tokenizer.json" in info.value.message and "vocabulary.json" in info.value.message
    assert "incompleto" in info.value.message
    assert_message_is_safe(info.value, tmp_path)


@pytest.mark.parametrize("name", [entry for entry in WHISPER_CONTENTS])
def test_whisper_missing_any_single_required_file_is_rejected(whisper_setup, name):
    root, manifest = whisper_setup
    (lr.whisper_model_dir(root) / name).unlink()
    with pytest.raises(lr.ResourceError) as info:
        lr.verify_whisper_model(root, manifest)
    assert info.value.kind == lr.KIND_WHISPER_INCOMPLETE
    assert name in info.value.message


def test_whisper_altered_file_with_same_size_is_rejected(whisper_setup, tmp_path):
    root, manifest = whisper_setup
    target = lr.whisper_model_dir(root) / "model.bin"
    data = bytearray(target.read_bytes())
    data[0] ^= 0xFF
    target.write_bytes(bytes(data))
    assert target.stat().st_size == len(WHISPER_CONTENTS["model.bin"])
    with pytest.raises(lr.ResourceError) as info:
        lr.verify_whisper_model(root, manifest)
    assert info.value.kind == lr.KIND_WHISPER_CORRUPT
    assert "SHA-256" in info.value.message and "model.bin" in info.value.message
    assert_message_is_safe(info.value, tmp_path)


def test_whisper_truncated_file_is_rejected(whisper_setup):
    root, manifest = whisper_setup
    (lr.whisper_model_dir(root) / "model.bin").write_bytes(b"short")
    with pytest.raises(lr.ResourceError) as info:
        lr.verify_whisper_model(root, manifest)
    assert info.value.kind == lr.KIND_WHISPER_CORRUPT


# --- Pacote Argos -------------------------------------------------------------------------------
def test_locate_argos_packages_reports_missing_package():
    other = FakePackage("en", "es", Path("x"))
    with pytest.raises(lr.ResourceError) as info:
        lr.locate_argos_packages(installed_packages=[other])
    assert info.value.kind == lr.KIND_ARGOS_MISSING
    assert "Argos" in info.value.message and "não está instalado" in info.value.message


def test_locate_argos_packages_applies_offline_environment_before_importing_argos(monkeypatch):
    import sys
    import types

    seen = {}
    package_module = types.ModuleType("argostranslate.package")

    def get_installed_packages():
        seen["chunk_type"] = __import__("os").environ.get("ARGOS_CHUNK_TYPE")
        return [FakePackage("en", "pt", Path("pacote"))]

    package_module.get_installed_packages = get_installed_packages
    parent = types.ModuleType("argostranslate")
    parent.package = package_module
    monkeypatch.setitem(sys.modules, "argostranslate", parent)
    monkeypatch.setitem(sys.modules, "argostranslate.package", package_module)
    monkeypatch.delenv("ARGOS_CHUNK_TYPE", raising=False)
    assert lr.locate_argos_packages() == (Path("pacote"),)
    assert seen["chunk_type"] == "MINISBD"


def test_locate_argos_packages_returns_only_matching_pair(tmp_path):
    packages = [
        FakePackage("en", "es", tmp_path / "es"),
        FakePackage("en", "pt", tmp_path / "pt"),
    ]
    assert lr.locate_argos_packages(installed_packages=packages) == (tmp_path / "pt",)


def test_verify_argos_package_variants(tmp_path):
    package = tmp_path / "pkg"
    manifest = build_files(package, ARGOS_CONTENTS)
    lr.verify_argos_package(package, manifest)

    (package / "sentencepiece.model").write_bytes(b"xx")
    with pytest.raises(lr.ResourceError) as corrupt:
        lr.verify_argos_package(package, manifest)
    assert corrupt.value.kind == lr.KIND_ARGOS_CORRUPT

    (package / "model" / "model.bin").unlink()
    with pytest.raises(lr.ResourceError) as incomplete:
        lr.verify_argos_package(package, manifest)
    assert incomplete.value.kind == lr.KIND_ARGOS_INCOMPLETE
    assert "model/model.bin" in incomplete.value.message

    with pytest.raises(lr.ResourceError) as missing:
        lr.verify_argos_package(tmp_path / "nao-existe", manifest)
    assert missing.value.kind == lr.KIND_ARGOS_MISSING
    assert_message_is_safe(missing.value, tmp_path)


# --- MiniSBD ------------------------------------------------------------------------------------
@pytest.fixture
def minisbd_setup(tmp_path):
    root = tmp_path / "models"
    (root / "minisbd").mkdir(parents=True)
    (root / "minisbd" / "en.onnx").write_bytes(ONNX_BYTES)
    package = tmp_path / "argos" / "translate-en_pt-1_9"
    package.mkdir(parents=True)
    return root, package


def test_ensure_minisbd_copies_verified_source_into_package(minisbd_setup):
    root, package = minisbd_setup
    target = lr.ensure_minisbd(package, root, onnx_resource())
    assert target == package / "minisbd" / "en.onnx"
    assert target.read_bytes() == ONNX_BYTES
    assert sorted(item.name for item in (package / "minisbd").iterdir()) == ["en.onnx"]


def test_ensure_minisbd_accepts_valid_model_already_in_package(minisbd_setup, tmp_path):
    root, package = minisbd_setup
    (package / "minisbd").mkdir()
    (package / "minisbd" / "en.onnx").write_bytes(ONNX_BYTES)
    empty_root = tmp_path / "sem-fonte"
    assert lr.ensure_minisbd(package, empty_root, onnx_resource()).is_file()


def test_ensure_minisbd_missing_everywhere_is_explicit(tmp_path):
    package = tmp_path / "pkg"
    package.mkdir()
    with pytest.raises(lr.ResourceError) as info:
        lr.ensure_minisbd(package, tmp_path / "models", onnx_resource())
    assert info.value.kind == lr.KIND_MINISBD_MISSING
    assert "MiniSBD" in info.value.message and "não foi encontrado" in info.value.message
    assert_message_is_safe(info.value, tmp_path)
    assert not (package / "minisbd").exists()


def test_ensure_minisbd_rejects_tampered_model_in_package_and_keeps_it(minisbd_setup, tmp_path):
    root, package = minisbd_setup
    (package / "minisbd").mkdir()
    tampered = package / "minisbd" / "en.onnx"
    tampered.write_bytes(b"adulterado")
    with pytest.raises(lr.ResourceError) as info:
        lr.ensure_minisbd(package, root, onnx_resource())
    assert info.value.kind == lr.KIND_MINISBD_CORRUPT
    assert "SHA-256" in info.value.message
    assert tampered.read_bytes() == b"adulterado"
    assert_message_is_safe(info.value, tmp_path)


def test_ensure_minisbd_rejects_tampered_source_and_copies_nothing(minisbd_setup):
    root, package = minisbd_setup
    (root / "minisbd" / "en.onnx").write_bytes(b"adulterado")
    with pytest.raises(lr.ResourceError) as info:
        lr.ensure_minisbd(package, root, onnx_resource())
    assert info.value.kind == lr.KIND_MINISBD_CORRUPT
    assert not (package / "minisbd" / "en.onnx").exists()


def test_ensure_minisbd_rejects_extra_onnx_files_in_package(minisbd_setup):
    root, package = minisbd_setup
    lr.ensure_minisbd(package, root, onnx_resource())
    (package / "minisbd" / "a-outro.onnx").write_bytes(b"x")
    with pytest.raises(lr.ResourceError) as info:
        lr.ensure_minisbd(package, root, onnx_resource())
    assert info.value.kind == lr.KIND_MINISBD_CORRUPT
    assert "a-outro.onnx" in info.value.message


def test_ensure_minisbd_leaves_no_temporary_files_after_copy(minisbd_setup):
    root, package = minisbd_setup
    lr.ensure_minisbd(package, root, onnx_resource())
    assert not list((package / "minisbd").glob("*.tmp"))


# --- Conjunto e ausência de rede ----------------------------------------------------------------
@pytest.fixture
def full_setup(tmp_path):
    root = tmp_path / "models"
    whisper = build_files(root / "whisper" / lr.WHISPER_MODEL_NAME, WHISPER_CONTENTS)
    (root / "minisbd").mkdir(parents=True)
    (root / "minisbd" / "en.onnx").write_bytes(ONNX_BYTES)
    package = tmp_path / "argos" / "translate-en_pt-1_9"
    argos = build_files(package, ARGOS_CONTENTS)
    return root, package, whisper, argos


def prepare(root, package, whisper, argos):
    return lr.prepare_local_resources(
        root,
        installed_packages=[FakePackage("en", "pt", package)],
        whisper_files=whisper,
        argos_files=argos,
        minisbd_file=onnx_resource(),
    )


def test_prepare_local_resources_verifies_everything_and_places_minisbd(full_setup):
    root, package, whisper, argos = full_setup
    resources = prepare(root, package, whisper, argos)
    assert resources.whisper_dir == lr.whisper_model_dir(root)
    assert resources.argos_packages == (package,)
    assert resources.minisbd_files == (package / "minisbd" / "en.onnx",)
    assert resources.minisbd_files[0].read_bytes() == ONNX_BYTES


def test_prepare_never_touches_the_network_on_success(full_setup, no_network):
    prepare(*full_setup)
    assert no_network == []


@pytest.mark.parametrize(
    "break_it",
    [
        lambda root, package: (lr.whisper_model_dir(root) / "model.bin").unlink(),
        lambda root, package: (lr.whisper_model_dir(root) / "tokenizer.json").write_bytes(b"x"),
        lambda root, package: (root / "minisbd" / "en.onnx").unlink(),
        lambda root, package: (package / "model" / "model.bin").write_bytes(b"x"),
    ],
    ids=["whisper-sem-model", "whisper-adulterado", "minisbd-ausente", "argos-adulterado"],
)
def test_failures_never_trigger_a_download_or_a_network_call(full_setup, no_network, break_it):
    root, package, whisper, argos = full_setup
    break_it(root, package)
    with pytest.raises(lr.ResourceError):
        prepare(root, package, whisper, argos)
    assert no_network == []


def test_prepare_reports_missing_argos_package_before_anything_else_is_copied(
    full_setup, no_network
):
    root, package, whisper, argos = full_setup
    with pytest.raises(lr.ResourceError) as info:
        lr.prepare_local_resources(
            root,
            installed_packages=[],
            whisper_files=whisper,
            argos_files=argos,
            minisbd_file=onnx_resource(),
        )
    assert info.value.kind == lr.KIND_ARGOS_MISSING
    assert not (package / "minisbd").exists()
    assert no_network == []


# --- Nenhum código de download no aplicativo ----------------------------------------------------
SOURCE_DIR = Path(lr.__file__).parent
FORBIDDEN_IN_RUNTIME = (
    "urlopen",
    "urlretrieve",
    "update_package_index",
    "install_from_path",
    ".download(",
    "snapshot_download",
    "hf_hub_download",
    "get_available_packages",
)


@pytest.mark.parametrize("module", ["local_resources.py", "live_translator.py", "app.py"])
def test_runtime_modules_contain_no_download_code(module):
    text = (SOURCE_DIR / module).read_text(encoding="utf-8")
    for token in FORBIDDEN_IN_RUNTIME:
        assert token not in text, f"{module} contém {token!r}"
    assert not re.search(r"^\s*(from|import)\s+.*model_installer", text, re.MULTILINE)
    assert 'WhisperModel("distil-small.en"' not in text


# --- Distribuição portátil (pacote Argos junto dos modelos) -------------------------------------
def test_portable_argos_dir_is_used_when_present(tmp_path):
    root = tmp_path / "models"
    (root / "argos-packages").mkdir(parents=True)
    env = {lr.ENV_MODELS_DIR: str(root)}
    lr.apply_offline_environment(env)
    assert env[lr.ENV_ARGOS_PACKAGES_DIR] == str(root / "argos-packages")
    assert lr.portable_argos_dir(root) == root / "argos-packages"


def test_portable_argos_dir_is_ignored_when_absent(tmp_path):
    env = {lr.ENV_MODELS_DIR: str(tmp_path / "models")}
    lr.apply_offline_environment(env)
    assert lr.ENV_ARGOS_PACKAGES_DIR not in env


def test_explicit_argos_packages_dir_is_never_overridden(tmp_path):
    root = tmp_path / "models"
    (root / "argos-packages").mkdir(parents=True)
    env = {lr.ENV_MODELS_DIR: str(root), lr.ENV_ARGOS_PACKAGES_DIR: "outra-pasta"}
    lr.apply_offline_environment(env)
    assert env[lr.ENV_ARGOS_PACKAGES_DIR] == "outra-pasta"
