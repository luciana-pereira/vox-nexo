import queue
import re
import threading
import time
from pathlib import Path

from . import local_resources

# Impede consultas e downloads das bibliotecas. Precisa rodar ANTES de importar o Argos e o
# faster-whisper, que leem essas variáveis na importação.
local_resources.apply_offline_environment()

import argostranslate.settings  # noqa: E402
import argostranslate.translate  # noqa: E402
import av  # noqa: E402
import numpy as np  # noqa: E402
import soundcard as sc  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402

SAMPLE_RATE = 16000
WINDOW_SECONDS = 3
OVERLAP_SECONDS = 2
BLOCK_SECONDS = 0.25


def remove_repeated_prefix(previous_text, current_text):
    previous_words = previous_text.split()
    current_words = current_text.split()
    previous_normalized = [re.sub(r"\W", "", word).casefold() for word in previous_words]
    current_normalized = [re.sub(r"\W", "", word).casefold() for word in current_words]

    for overlap in range(min(len(previous_words), len(current_words)), 0, -1):
        if previous_normalized[-overlap:] == current_normalized[:overlap]:
            return " ".join(current_words[overlap:]).strip()

    if " ".join(previous_normalized) == " ".join(current_normalized):
        return ""
    return current_text.strip()


MINISBD_SENTENCIZER = "MiniSBDSentencizer"


def load_whisper_model(model_dir):
    """Carrega o Whisper do diretório local verificado. Nunca usa um identificador remoto."""
    directory = Path(model_dir)
    if not directory.is_dir():
        raise local_resources.ResourceError(
            local_resources.KIND_WHISPER_MISSING,
            "O modelo de reconhecimento de fala (Whisper distil-small.en) não foi encontrado. "
            + local_resources.INSTALL_HINT,
        )
    return WhisperModel(str(directory), compute_type="int8", local_files_only=True)


def get_local_translation():
    """Devolve a tradução local en→pt com o MiniSBD. Nunca baixa nada nem usa o Stanza."""
    if argostranslate.settings.chunk_type != argostranslate.settings.ChunkType.MINISBD:
        raise local_resources.ResourceError(
            local_resources.KIND_SEGMENTER,
            "O segmentador de sentenças do Argos não está configurado para o MiniSBD. "
            "Reinicie o aplicativo; se o problema continuar, reinstale-o.",
        )
    try:
        translation = argostranslate.translate.get_translation_from_codes("en", "pt")
    except Exception as error:
        raise local_resources.ResourceError(
            local_resources.KIND_ARGOS_MISSING,
            "O pacote de tradução do Argos (inglês → português) não está disponível. "
            + local_resources.INSTALL_HINT,
        ) from error
    if translation is None:
        raise local_resources.ResourceError(
            local_resources.KIND_ARGOS_MISSING,
            "O pacote de tradução do Argos (inglês → português) não está disponível. "
            + local_resources.INSTALL_HINT,
        )
    sentencizer = getattr(getattr(translation, "underlying", translation), "sentencizer", None)
    if sentencizer is not None and type(sentencizer).__name__ != MINISBD_SENTENCIZER:
        raise local_resources.ResourceError(
            local_resources.KIND_SEGMENTER,
            "O Argos escolheu um segmentador de sentenças diferente do MiniSBD. O VoxNexo não "
            "usa o Stanza como alternativa. " + local_resources.INSTALL_HINT,
        )
    return translation


class LiveTranslator:
    def __init__(self, speaker_name, event_callback):
        self.speaker_name = speaker_name
        self.event_callback = event_callback
        self.stop_event = threading.Event()
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()

    def _emit(self, event_type, **payload):
        self.event_callback((event_type, payload))

    def _run(self):
        try:
            self.started_at = time.monotonic()
            self.previous_window_text = ""
            self._emit("status", message="Verificando modelos locais...")
            resources = local_resources.prepare_local_resources()

            self._emit("status", message="Carregando reconhecimento de fala...")
            model = load_whisper_model(resources.whisper_dir)

            self._emit("status", message="Preparando tradução local...")
            translation = get_local_translation()
            # Carrega o segmentador e o tradutor agora: uma falha aparece antes da captura.
            translation.translate("Ready.")

            speaker = sc.get_speaker(self.speaker_name)
            loopback = sc.get_microphone(
                id=str(speaker.name),
                include_loopback=True,
            )
            if not loopback.isloopback:
                raise RuntimeError("A entrada selecionada não é um loopback de áudio.")

            self._emit(
                "status",
                message=f"Capturando somente o áudio de reprodução: {speaker.name}",
            )
            self._capture_loopback(loopback, model, translation)
        except local_resources.ResourceError as error:
            self._emit("error", message=error.message, title="Modelos locais indisponíveis")
        except Exception as error:
            self._emit("error", message=str(error))
        finally:
            self.stop_event.set()
            self._emit("stopped")

    def _capture_loopback(self, loopback, model, translation):
        channel_count = min(int(loopback.channels), 2)
        if channel_count < 1:
            raise RuntimeError("O dispositivo de reprodução não oferece canais de áudio.")

        errors = []
        for source_rate in (48000, 44100, 16000):
            if self.stop_event.is_set():
                return
            windows = queue.Queue(maxsize=1)
            capture_errors = queue.Queue(maxsize=1)
            capture_thread = threading.Thread(
                target=self._capture_windows,
                args=(loopback, source_rate, channel_count, windows, capture_errors),
                daemon=True,
            )
            capture_thread.start()

            while not self.stop_event.is_set():
                try:
                    window = windows.get(timeout=0.2)
                except queue.Empty:
                    if not capture_thread.is_alive():
                        break
                    continue
                self._transcribe_window(window, source_rate, model, translation)

            capture_thread.join(timeout=1)
            if not capture_errors.empty():
                errors.append(f"{source_rate} Hz: {capture_errors.get()}")
                continue
            return

        raise RuntimeError("Não foi possível abrir o loopback. " + " | ".join(errors))

    def _capture_windows(
        self,
        loopback,
        source_rate,
        channel_count,
        windows,
        capture_errors,
    ):
        block_frames = max(1024, int(source_rate * BLOCK_SECONDS))
        window_frames = int(source_rate * WINDOW_SECONDS)
        overlap_frames = int(source_rate * OVERLAP_SECONDS)
        audio_buffer = np.empty(0, dtype=np.float32)
        try:
            with loopback.recorder(
                samplerate=source_rate,
                channels=list(range(channel_count)),
                blocksize=block_frames,
            ) as recorder:
                while not self.stop_event.is_set():
                    audio_block = recorder.record(numframes=block_frames)
                    if audio_block.size == 0:
                        continue

                    mono_block = np.asarray(audio_block, dtype=np.float32).mean(axis=1)
                    audio_buffer = np.concatenate((audio_buffer, mono_block))
                    if len(audio_buffer) < window_frames:
                        continue

                    window = audio_buffer[-window_frames:].copy()
                    try:
                        windows.put_nowait(window)
                    except queue.Full:
                        try:
                            windows.get_nowait()
                        except queue.Empty:
                            pass
                        windows.put_nowait(window)

                    audio_buffer = audio_buffer[-overlap_frames:]
        except Exception as error:
            capture_errors.put(error)

    def _transcribe_window(self, window, source_rate, model, translation):
        audio_16khz = self._resample(window, source_rate)
        segments, _ = model.transcribe(
            audio_16khz,
            language="en",
            beam_size=3,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400},
            condition_on_previous_text=False,
        )
        current_text = " ".join(
            segment.text.strip() for segment in segments if segment.text.strip()
        ).strip()
        new_text = remove_repeated_prefix(self.previous_window_text, current_text)
        self.previous_window_text = current_text

        if new_text:
            translated_text = translation.translate(new_text)
            elapsed = int(time.monotonic() - self.started_at)
            self._emit(
                "result",
                timestamp=time.strftime("%H:%M:%S", time.gmtime(elapsed)),
                original=new_text,
                translated=translated_text,
            )

    @staticmethod
    def _resample(audio, source_rate):
        if source_rate == SAMPLE_RATE:
            return audio

        frame = av.AudioFrame.from_ndarray(
            audio.reshape(1, -1),
            format="fltp",
            layout="mono",
        )
        frame.sample_rate = source_rate
        resampler = av.AudioResampler(
            format="fltp",
            layout="mono",
            rate=SAMPLE_RATE,
        )
        converted = resampler.resample(frame)
        converted.extend(resampler.resample(None))
        return np.concatenate([item.to_ndarray()[0] for item in converted])
