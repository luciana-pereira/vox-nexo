import hashlib
import io
import os

import pytest

from tradutor_ao_vivo import local_resources as lr
from tradutor_ao_vivo import model_installer as mi

GOOD = b"conteudo-valido"


def resource(data=GOOD, name="arquivo.bin"):
    return lr.ResourceFile(name, hashlib.sha256(data).hexdigest(), len(data))


def writer(data):
    def obtain(path):
        path.write_bytes(data)

    return obtain


def test_install_file_writes_verified_content(tmp_path):
    target = tmp_path / "destino" / "arquivo.bin"
    assert mi.install_file(resource(), target, writer(GOOD), log=lambda text: None) is True
    assert target.read_bytes() == GOOD
    assert [item.name for item in target.parent.iterdir()] == ["arquivo.bin"]


def test_install_file_discards_content_that_fails_sha256(tmp_path):
    target = tmp_path / "destino" / "arquivo.bin"
    with pytest.raises(mi.InstallError) as info:
        mi.install_file(resource(), target, writer(b"outro-conteudo"), log=lambda text: None)
    assert "SHA-256" in str(info.value)
    assert not target.exists()
    assert list(target.parent.iterdir()) == []


def test_install_file_keeps_existing_valid_file_without_fetching(tmp_path):
    target = tmp_path / "arquivo.bin"
    target.write_bytes(GOOD)

    def must_not_run(path):
        raise AssertionError("não deveria obter de novo")

    assert mi.install_file(resource(), target, must_not_run, log=lambda text: None) is False


def test_install_file_replaces_an_altered_file_only_with_verified_content(tmp_path):
    target = tmp_path / "arquivo.bin"
    target.write_bytes(b"adulterado")
    mi.install_file(resource(), target, writer(GOOD), log=lambda text: None)
    assert target.read_bytes() == GOOD


@pytest.mark.parametrize("url", ["http://exemplo.org/a", "file:///etc/passwd", "ftp://x/y"])
def test_https_download_rejects_non_https_urls(url, tmp_path):
    with pytest.raises(mi.InstallError):
        mi.https_download(url, tmp_path / "x")


def test_install_whisper_uses_pinned_revision_urls_and_verifies(tmp_path):
    files = (resource(b"a", "model.bin"), resource(b"b", "vocabulary.json"))
    data = {"model.bin": b"a", "vocabulary.json": b"b"}
    requested = []

    def fetch(url, destination):
        requested.append(url)
        destination.write_bytes(data[url.rsplit("/", 1)[1]])

    mi.install_whisper(tmp_path, fetch=fetch, files=files, log=lambda text: None)
    base = f"https://huggingface.co/{lr.WHISPER_REPO_ID}/resolve/{lr.WHISPER_REVISION}/"
    assert requested == [base + "model.bin", base + "vocabulary.json"]
    assert (lr.whisper_model_dir(tmp_path) / "model.bin").read_bytes() == b"a"


def test_install_whisper_rejects_wrong_download_and_keeps_directory_clean(tmp_path):
    files = (resource(b"a", "model.bin"),)

    def fetch(url, destination):
        destination.write_bytes(b"corrompido")

    with pytest.raises(mi.InstallError):
        mi.install_whisper(tmp_path, fetch=fetch, files=files, log=lambda text: None)
    assert list(lr.whisper_model_dir(tmp_path).iterdir()) == []


def test_install_minisbd_source_uses_pinned_url(tmp_path):
    requested = []

    def fetch(url, destination):
        requested.append(url)
        destination.write_bytes(GOOD)

    mi.install_minisbd_source(
        tmp_path, fetch=fetch, expected=resource(name="en.onnx"), log=lambda text: None
    )
    assert requested == [lr.MINISBD_URL]
    assert lr.minisbd_source_file(tmp_path).read_bytes() == GOOD


def test_install_from_source_dir_copies_without_any_download(tmp_path):
    source = tmp_path / "origem"
    (source / "whisper" / lr.WHISPER_MODEL_NAME).mkdir(parents=True)
    (source / "whisper" / lr.WHISPER_MODEL_NAME / "model.bin").write_bytes(b"a")
    (source / "minisbd").mkdir()
    (source / "minisbd" / "en.onnx").write_bytes(GOOD)

    def no_fetch(url, destination):
        raise AssertionError("não deveria baixar")

    destination = tmp_path / "destino"
    quiet = lambda text: None  # noqa: E731
    mi.install_whisper(
        destination,
        fetch=no_fetch,
        source_dir=source,
        files=(resource(b"a", "model.bin"),),
        log=quiet,
    )
    mi.install_minisbd_source(
        destination,
        fetch=no_fetch,
        source_dir=source,
        expected=resource(name="en.onnx"),
        log=quiet,
    )
    assert (lr.whisper_model_dir(destination) / "model.bin").read_bytes() == b"a"
    assert lr.minisbd_source_file(destination).read_bytes() == GOOD


def test_install_from_source_dir_reports_missing_source_file(tmp_path):
    with pytest.raises(mi.InstallError):
        mi.install_whisper(
            tmp_path / "destino",
            source_dir=tmp_path / "vazia",
            files=(resource(b"a", "model.bin"),),
            log=lambda text: None,
        )


def test_check_reports_failure_in_portuguese_without_network(monkeypatch, tmp_path):
    def failing(root=None, **kwargs):
        raise lr.ResourceError(lr.KIND_WHISPER_MISSING, "O modelo não foi encontrado.")

    monkeypatch.setattr(lr, "prepare_local_resources", failing)
    lines = []
    assert mi.check(tmp_path, log=lines.append) == 1
    assert lines == ["FALHA: O modelo não foi encontrado."]


def test_check_returns_zero_when_everything_matches(monkeypatch, tmp_path):
    monkeypatch.setattr(lr, "prepare_local_resources", lambda root=None, **kw: object())
    lines = []
    assert mi.check(tmp_path, log=lines.append) == 0
    assert "conferem" in lines[0]


def test_main_check_uses_the_given_models_dir(monkeypatch, tmp_path, capsys):
    seen = {}

    def fake_prepare(root=None, **kwargs):
        seen["root"] = root
        return object()

    monkeypatch.setattr(lr, "prepare_local_resources", fake_prepare)
    assert mi.main(["--check", "--models-dir", str(tmp_path)]) == 0
    assert seen["root"] == tmp_path
    assert "conferem" in capsys.readouterr().out


def test_main_reports_install_error_with_exit_code_one(monkeypatch, capsys):
    def failing(root=None, **kwargs):
        raise mi.InstallError("Falha simulada.")

    monkeypatch.setattr(mi, "install_all", failing)
    assert mi.main([]) == 1
    assert "Falha simulada." in capsys.readouterr().out


def test_install_all_ends_with_the_runtime_verification(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr(mi, "install_whisper", lambda root, **kw: called.append("whisper"))
    monkeypatch.setattr(mi, "install_minisbd_source", lambda root, **kw: called.append("minisbd"))
    sentinel = object()
    monkeypatch.setattr(lr, "prepare_local_resources", lambda root=None, **kw: sentinel)
    result = mi.install_all(
        tmp_path, argos_installer=lambda log: called.append("argos"), log=lambda t: None
    )
    assert called == ["whisper", "minisbd", "argos"]
    assert result is sentinel


def test_installer_log_never_prints_absolute_paths(tmp_path):
    output = io.StringIO()
    target = tmp_path / "arquivo.bin"
    mi.install_file(resource(), target, writer(GOOD), log=lambda text: output.write(text + "\n"))
    assert str(tmp_path) not in output.getvalue()


def test_install_all_portable_points_argos_to_the_models_folder(monkeypatch, tmp_path):
    monkeypatch.setenv(lr.ENV_ARGOS_PACKAGES_DIR, "valor-anterior")
    monkeypatch.setattr(mi, "install_whisper", lambda root, **kw: None)
    monkeypatch.setattr(mi, "install_minisbd_source", lambda root, **kw: None)
    monkeypatch.setattr(lr, "prepare_local_resources", lambda root=None, **kw: object())
    seen = {}

    def argos_installer(log):
        seen["packages_dir"] = os.environ[lr.ENV_ARGOS_PACKAGES_DIR]

    mi.install_all(tmp_path, argos_installer=argos_installer, portable=True, log=lambda t: None)
    assert seen["packages_dir"] == str(tmp_path / "argos-packages")
    assert (tmp_path / "argos-packages").is_dir()


def test_install_all_without_portable_does_not_touch_the_argos_environment(monkeypatch, tmp_path):
    monkeypatch.setenv(lr.ENV_ARGOS_PACKAGES_DIR, "valor-anterior")
    monkeypatch.setattr(mi, "install_whisper", lambda root, **kw: None)
    monkeypatch.setattr(mi, "install_minisbd_source", lambda root, **kw: None)
    monkeypatch.setattr(lr, "prepare_local_resources", lambda root=None, **kw: object())
    mi.install_all(tmp_path, argos_installer=lambda log: None, log=lambda t: None)
    assert os.environ[lr.ENV_ARGOS_PACKAGES_DIR] == "valor-anterior"
    assert not (tmp_path / "argos-packages").exists()
