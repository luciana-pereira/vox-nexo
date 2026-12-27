import io
import sys
from types import SimpleNamespace

import pytest

from tradutor_ao_vivo import local_resources as lr
from tradutor_ao_vivo import selfcheck


def test_parse_arguments_ignores_normal_startup():
    assert selfcheck.parse_arguments([]) == (False, None)
    assert selfcheck.parse_arguments(["--output", "x.txt"]) == (False, None)


@pytest.mark.parametrize(
    "argv, expected",
    [
        (["--check-resources"], (True, None)),
        (["--check-resources", "--output", "saida.txt"], (True, "saida.txt")),
        (["--check-resources", "--output=saida.txt"], (True, "saida.txt")),
        (["--check-resources", "--output"], (True, None)),
        (["--check-resources", "--desconhecido", "1"], (True, None)),
    ],
)
def test_parse_arguments_accepts_the_check_flag(argv, expected):
    assert selfcheck.parse_arguments(argv) == expected


def test_failure_in_a_resource_is_reported_in_portuguese(monkeypatch, tmp_path):
    def failing():
        raise lr.ResourceError(lr.KIND_WHISPER_CORRUPT, "O modelo está corrompido.")

    monkeypatch.setattr(lr, "prepare_local_resources", failing)
    stream = io.StringIO()
    output = tmp_path / "resultado.txt"
    assert selfcheck.run_self_check(output, stream) == 1
    assert stream.getvalue() == "FALHA  O modelo está corrompido.\n"
    assert output.read_text(encoding="utf-8") == stream.getvalue()


def test_unexpected_error_exposes_only_the_exception_type(monkeypatch):
    def failing():
        raise RuntimeError("segredo no caminho C:\\Users\\alguem\\x")

    monkeypatch.setattr(lr, "prepare_local_resources", failing)
    stream = io.StringIO()
    assert selfcheck.run_self_check(None, stream) == 2
    assert stream.getvalue() == "FALHA  erro inesperado (RuntimeError)\n"


def test_success_loads_whisper_from_the_verified_directory_and_translates(monkeypatch, tmp_path):
    from tradutor_ao_vivo import live_translator as lt

    loaded = []
    monkeypatch.setattr(
        lr, "prepare_local_resources", lambda: lr.LocalResources(tmp_path, (tmp_path,), (tmp_path,))
    )
    monkeypatch.setattr(lt, "load_whisper_model", lambda path: loaded.append(path))
    translation = SimpleNamespace(translate=lambda text: f"pt:{text}")
    monkeypatch.setattr(lt, "get_local_translation", lambda: translation)
    stream = io.StringIO()
    assert selfcheck.run_self_check(None, stream) == 0
    assert loaded == [tmp_path]
    lines = stream.getvalue().splitlines()
    assert [line[:2] for line in lines] == ["OK", "OK", "OK"]
    assert lines[-1].endswith("pt:Hello. How are you?")


def test_missing_stdout_in_a_windowed_executable_does_not_break(monkeypatch, tmp_path):
    monkeypatch.setattr(
        lr,
        "prepare_local_resources",
        lambda: (_ for _ in ()).throw(lr.ResourceError(lr.KIND_WHISPER_MISSING, "ausente")),
    )
    monkeypatch.setattr(sys, "stdout", None)
    output = tmp_path / "resultado.txt"
    assert selfcheck.run_self_check(output) == 1
    assert output.read_text(encoding="utf-8") == "FALHA  ausente\n"


def test_app_main_dispatches_the_self_check_without_opening_a_window(monkeypatch):
    from tradutor_ao_vivo import app

    monkeypatch.setattr(selfcheck, "run_self_check", lambda output=None, stream=None: 7)
    monkeypatch.setattr(
        app, "load_brand_font", lambda: pytest.fail("não deveria abrir a interface")
    )
    with pytest.raises(SystemExit) as info:
        app.main(["--check-resources"])
    assert info.value.code == 7
