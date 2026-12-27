import os
from types import SimpleNamespace

import pytest

from tradutor_ao_vivo import live_translator as lt
from tradutor_ao_vivo import local_resources as lr


class MiniSBDSentencizer:
    pass


class StanzaSentencizer:
    pass


class FakeTranslation:
    def __init__(self, sentencizer):
        self.underlying = SimpleNamespace(sentencizer=sentencizer)
        self.calls = []

    def translate(self, text):
        self.calls.append(text)
        return f"pt:{text}"


@pytest.fixture
def minisbd_setting(monkeypatch):
    settings = lt.argostranslate.settings
    monkeypatch.setattr(settings, "chunk_type", settings.ChunkType.MINISBD)


def test_importing_the_module_applies_the_offline_environment():
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    assert os.environ["TRANSFORMERS_OFFLINE"] == "1"
    assert os.environ["ARGOS_CHUNK_TYPE"] == "MINISBD"
    assert lt.argostranslate.settings.chunk_type == lt.argostranslate.settings.ChunkType.MINISBD


# --- Whisper por diretório local ----------------------------------------------------------------
def test_load_whisper_model_passes_the_local_directory_not_a_remote_identifier(
    monkeypatch, tmp_path
):
    calls = []

    def fake_model(*args, **kwargs):
        calls.append((args, kwargs))
        return "modelo"

    monkeypatch.setattr(lt, "WhisperModel", fake_model)
    assert lt.load_whisper_model(tmp_path) == "modelo"
    assert calls == [((str(tmp_path),), {"compute_type": "int8", "local_files_only": True})]


def test_load_whisper_model_refuses_a_missing_directory_instead_of_downloading(
    monkeypatch, tmp_path
):
    def must_not_run(*args, **kwargs):
        raise AssertionError("não deveria carregar nem baixar")

    monkeypatch.setattr(lt, "WhisperModel", must_not_run)
    with pytest.raises(lr.ResourceError) as info:
        lt.load_whisper_model(tmp_path / "nao-existe")
    assert info.value.kind == lr.KIND_WHISPER_MISSING
    assert str(tmp_path) not in info.value.message


# --- MiniSBD e ausência de fallback para o Stanza -----------------------------------------------
def test_get_local_translation_accepts_minisbd(monkeypatch, minisbd_setting):
    translation = FakeTranslation(MiniSBDSentencizer())
    monkeypatch.setattr(
        lt.argostranslate.translate, "get_translation_from_codes", lambda a, b: translation
    )
    assert lt.get_local_translation() is translation


def test_get_local_translation_rejects_stanza_as_fallback(monkeypatch, minisbd_setting):
    monkeypatch.setattr(
        lt.argostranslate.translate,
        "get_translation_from_codes",
        lambda a, b: FakeTranslation(StanzaSentencizer()),
    )
    with pytest.raises(lr.ResourceError) as info:
        lt.get_local_translation()
    assert info.value.kind == lr.KIND_SEGMENTER
    assert "não usa o Stanza" in info.value.message


def test_get_local_translation_rejects_a_wrong_chunk_type(monkeypatch):
    settings = lt.argostranslate.settings
    monkeypatch.setattr(settings, "chunk_type", settings.ChunkType.STANZA)

    def must_not_run(a, b):
        raise AssertionError("não deveria nem pedir a tradução")

    monkeypatch.setattr(lt.argostranslate.translate, "get_translation_from_codes", must_not_run)
    with pytest.raises(lr.ResourceError) as info:
        lt.get_local_translation()
    assert info.value.kind == lr.KIND_SEGMENTER


@pytest.mark.parametrize("failure", ["raises", "none"])
def test_get_local_translation_reports_a_missing_argos_package(
    monkeypatch, minisbd_setting, failure
):
    def lookup(a, b):
        if failure == "raises":
            raise AttributeError("sem pacote")
        return None

    monkeypatch.setattr(lt.argostranslate.translate, "get_translation_from_codes", lookup)
    with pytest.raises(lr.ResourceError) as info:
        lt.get_local_translation()
    assert info.value.kind == lr.KIND_ARGOS_MISSING


def test_get_local_translation_never_installs_or_downloads(monkeypatch, minisbd_setting):
    import argostranslate.package

    for name in ("update_package_index", "get_available_packages", "install_from_path"):

        def forbidden(*args, _name=name, **kwargs):
            raise AssertionError(f"{_name} não deve ser chamado")

        monkeypatch.setattr(argostranslate.package, name, forbidden)
    monkeypatch.setattr(
        lt.argostranslate.translate,
        "get_translation_from_codes",
        lambda a, b: (_ for _ in ()).throw(AttributeError("sem pacote")),
    )
    with pytest.raises(lr.ResourceError):
        lt.get_local_translation()


# --- Ciclo da sessão: erros claros e carga local ------------------------------------------------
def run_session(monkeypatch, *, prepare):
    events = []
    monkeypatch.setattr(lt.local_resources, "prepare_local_resources", prepare)
    translator = lt.LiveTranslator("Alto-falantes", events.append)
    translator._run()
    return events


def test_session_reports_resource_errors_in_portuguese_and_stops(monkeypatch):
    def prepare():
        raise lr.ResourceError(lr.KIND_WHISPER_CORRUPT, "O modelo está corrompido.")

    def must_not_run(*args, **kwargs):
        raise AssertionError("não deveria carregar o Whisper")

    monkeypatch.setattr(lt, "WhisperModel", must_not_run)
    events = run_session(monkeypatch, prepare=prepare)
    kinds = [event for event, _ in events]
    assert kinds == ["status", "error", "stopped"]
    error = events[1][1]
    assert error == {
        "message": "O modelo está corrompido.",
        "title": "Modelos locais indisponíveis",
    }


def test_session_loads_whisper_from_the_verified_directory_and_warms_up_translation(
    monkeypatch, tmp_path
):
    loaded = []
    translation = FakeTranslation(MiniSBDSentencizer())
    monkeypatch.setattr(lt, "load_whisper_model", lambda path: loaded.append(path) or "modelo")
    monkeypatch.setattr(lt, "get_local_translation", lambda: translation)

    def no_speaker(name):
        raise RuntimeError("sem saída de áudio")

    monkeypatch.setattr(lt, "sc", SimpleNamespace(get_speaker=no_speaker))
    events = run_session(
        monkeypatch, prepare=lambda: lr.LocalResources(tmp_path, (tmp_path,), (tmp_path,))
    )
    assert loaded == [tmp_path]
    assert translation.calls == ["Ready."]
    messages = [payload["message"] for event, payload in events if event == "status"]
    assert messages == [
        "Verificando modelos locais...",
        "Carregando reconhecimento de fala...",
        "Preparando tradução local...",
    ]
    assert events[-2] == ("error", {"message": "sem saída de áudio"})
    assert events[-1][0] == "stopped"
