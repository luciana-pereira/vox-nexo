"""Integração com os modelos reais. Só roda com VOXNEXO_RUN_INTEGRATION=1.

Pré-requisitos (ver o README, seção 'Modelos locais'): a pasta de modelos apontada por
VOXNEXO_MODELS_DIR com o Whisper e o ``en.onnx`` instalados, e o pacote Argos en→pt instalado no
diretório de dados do Argos. Não baixa nada. A CI não define a variável e pula estes testes.
"""

import os
import sys

import numpy as np
import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("VOXNEXO_RUN_INTEGRATION") != "1",
    reason="defina VOXNEXO_RUN_INTEGRATION=1 e instale os modelos locais",
)

_events = []
_state = {"recording": False}


def _audit(event, args):
    if not _state["recording"]:
        return
    if event == "socket.getaddrinfo":
        _events.append((event, str(args[0])))
    elif event == "socket.connect":
        _events.append((event, str(args[1])))
    elif event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
        name = os.fsdecode(args[0]).lower()
        if name.endswith((".pt", ".pth", ".pkl", ".pickle")):
            _events.append((event, name))


sys.addaudithook(_audit)


@pytest.fixture
def recording():
    _events.clear()
    _state["recording"] = True
    yield _events
    _state["recording"] = False


def test_manifest_matches_the_real_whisper_files():
    from tradutor_ao_vivo import local_resources as lr

    directory = lr.verify_whisper_model()
    assert directory.is_dir()


def test_manifest_matches_the_real_minisbd_source():
    from tradutor_ao_vivo import local_resources as lr

    source = lr.minisbd_source_file()
    assert lr.file_matches(source, lr.MINISBD_FILE)


def test_prepare_verifies_argos_package_and_places_minisbd(recording):
    from tradutor_ao_vivo import local_resources as lr

    resources = lr.prepare_local_resources()
    assert resources.whisper_dir == lr.whisper_model_dir()
    assert len(resources.argos_packages) >= 1
    for model_file in resources.minisbd_files:
        assert model_file.name == "en.onnx"
        assert lr.file_matches(model_file, lr.MINISBD_FILE)
    assert recording == []


def test_real_minisbd_tampered_copy_is_rejected(tmp_path):
    from tradutor_ao_vivo import local_resources as lr

    package = tmp_path / "pacote"
    (package / "minisbd").mkdir(parents=True)
    data = bytearray(lr.minisbd_source_file().read_bytes())
    data[len(data) // 2] ^= 0xFF  # um único byte alterado, mesmo tamanho
    (package / "minisbd" / "en.onnx").write_bytes(bytes(data))
    with pytest.raises(lr.ResourceError) as info:
        lr.ensure_minisbd(package)
    assert info.value.kind == lr.KIND_MINISBD_CORRUPT


def test_argos_selects_minisbd_and_translates_without_network_or_stanza(recording):
    from tradutor_ao_vivo import live_translator as lt
    from tradutor_ao_vivo import local_resources as lr

    lr.prepare_local_resources()
    translation = lt.get_local_translation()
    sentencizer = translation.underlying.sentencizer
    assert type(sentencizer).__name__ == "MiniSBDSentencizer"
    assert sentencizer.split_sentences("Hello. How are you? I am fine!") == [
        "Hello.",
        "How are you?",
        "I am fine!",
    ]
    translated = translation.translate("Hello. How are you? I am fine!")
    assert "Olá" in translated
    assert recording == []  # nenhuma consulta de rede e nenhum modelo .pt (Stanza) aberto


def test_real_whisper_loads_from_the_local_directory_and_runs(recording):
    from tradutor_ao_vivo import live_translator as lt
    from tradutor_ao_vivo import local_resources as lr

    model = lt.load_whisper_model(lr.verify_whisper_model())
    segments, info = model.transcribe(
        np.zeros(32000, dtype=np.float32),  # 2 s de silêncio sintético, sem áudio real
        language="en",
        vad_filter=True,
        condition_on_previous_text=False,
    )
    assert list(segments) == []
    assert info.language == "en"
    assert recording == []


def test_real_self_check_passes_and_reports_in_portuguese(tmp_path, recording):
    from tradutor_ao_vivo import selfcheck

    output = tmp_path / "resultado.txt"
    assert selfcheck.run_self_check(output, stream=None) == 0
    lines = output.read_text(encoding="utf-8").splitlines()
    assert [line[:2] for line in lines] == ["OK", "OK", "OK"]
    assert "Olá" in lines[-1]
    assert recording == []
