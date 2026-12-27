# VoxNexo

[Português](README.md) | English

VoxNexo is a Windows desktop application that captures the audio played by the computer, transcribes English speech, and shows the Portuguese translation. All processing happens on the computer itself: the application does not open the microphone, does not save audio to a file, and does not send audio or text to external services.

The project is a functional prototype, version 1.0.0.

## Goal

I built VoxNexo to follow classes, courses, talks, and videos in English without depending on the subtitles offered by the content. The audience I have in mind is professionals who study or work with English material and prefer to read in Portuguese.

## The problem

A lot of English content has no subtitles, or only English subtitles. Real-time translation services usually send the audio to the cloud, require an account, and work only inside a specific program. I wanted a tool that would:

- work with any program that plays sound on Windows (browser, media player, course platform);
- keep the audio and the text on the computer;
- keep working without internet access after installation.

## Features

- Lists the Windows audio outputs and captures only the output I choose, through WASAPI loopback. No microphone is opened.
- Transcribes English speech with Whisper `distil-small.en`, run locally by `faster-whisper`.
- Translates each new segment into Portuguese with Argos Translate, also locally, with sentence segmentation by MiniSBD.
- Uses 3 s audio windows with 2 s of overlap and removes from the text the part that already appeared in the previous window.
- Shows, for each segment, the time relative to the start of the session, the original text, and the translation, as well as the session state and the segment count.
- Exports the session to a Word document (`.docx`) only when I ask for it and to the destination I choose.
- Verifies the local models by SHA-256 before each session. If a model is missing, incomplete, or altered, the session does not start, and the error message is shown in Portuguese.
- Provides a headless self-check (`--check-resources`) that verifies the models, loads Whisper, and translates a test sentence.

## Technologies

| Area | Technology |
| --- | --- |
| Language | Python 3.13 |
| Interface | Tkinter, with the bundled Manrope font |
| Audio capture | SoundCard (WASAPI loopback) |
| Resampling | PyAV and NumPy |
| Transcription | faster-whisper (CTranslate2) with the `distil-small.en` model |
| Translation | Argos Translate, English → Portuguese package 1.9 |
| Sentence segmentation | MiniSBD (ONNX model run by ONNX Runtime) |
| Export | python-docx |
| Quality | pytest, Ruff, and GitHub Actions (Windows, Python 3.13) |
| Packaging | PyInstaller (executable) and Inno Setup (installer, configured but not tested yet) |

## Architecture overview

I organized the application into three layers that run on separate threads:

- **Interface** (`app.py`): Tkinter window, output selection, buttons, and display of results.
- **Translation session** (`live_translator.py`): verifies and loads the models, receives audio windows, transcribes, removes repetitions, and translates.
- **Capture** (internal thread of the session): reads the loopback and builds the audio windows.

The layers communicate through queues. A separate module (`local_resources.py`) locates and verifies the models, and model installation (`model_installer.py`) is kept outside the application. Details are in [ARCHITECTURE.md](ARCHITECTURE.md) (in Portuguese).

## How it works

```mermaid
flowchart LR
    A[Video, class, or talk] --> B[Selected audio output]
    B --> C[WASAPI loopback]
    C --> D[3 s windows<br/>single-slot queue]
    D --> E[Whisper distil-small.en]
    E --> F[Repeated-text removal]
    F --> G[Argos Translate + MiniSBD]
    G --> H[Interface]
    H -. user action .-> I[.docx export]
```

1. I choose the audio output and click **Iniciar tradução** (Start translation).
2. The application verifies the local models, loads Whisper, and prepares the translator before it starts capturing.
3. The capture converts the audio to mono and builds a 3 s window for every 1 s of new audio.
4. Each window is resampled to 16 kHz and transcribed. Text that repeats the end of the previous window is removed.
5. The new text is translated and shown on screen with the relative time.
6. If transcription cannot keep up with capture, the oldest window is discarded to prioritize recent audio.

## Environment requirements

- Windows with an active audio output. I tested it on Windows 11; Windows 10 has not been tested.
- Python 3.13 to run from source.
- About 420 MB of free space for the local models.
- Internet access only to install the dependencies and the models. After that, the application works without network access.
- Inno Setup 6, only to build the installer.

## Installation

In PowerShell, at the project root:

```powershell
py -3.13 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

In CMD, activate the environment with `.venv\Scripts\activate.bat`. The `dev` extra installs pytest and Ruff; the `build` extra installs PyInstaller.

## Local models

The application only uses models that are already installed and verified. It never downloads anything during use. Installation is a separate step:

```powershell
python scripts\install_translation_model.py
```

| Resource | Source | Installation location |
| --- | --- | --- |
| Whisper `distil-small.en` (5 files, 336 MB) | `Systran/faster-distil-whisper-small.en` on Hugging Face, pinned revision `ef77d905…` | `<models folder>\whisper\distil-small.en\` |
| MiniSBD `en.onnx` (188 KB) | MiniSBD release v0.0.1 on GitHub | `<models folder>\minisbd\en.onnx`, later copied into the Argos package |
| Argos English → Portuguese package 1.9 (82 MB) | Argos Translate package index | Argos data directory, or `<models folder>\argos-packages\` in portable mode |

The installer downloads each file over HTTPS to a temporary file, checks its size and SHA-256, and only then moves it to its destination. Files that do not match are discarded.

The `<models folder>` is resolved in this order:

1. the `VOXNEXO_MODELS_DIR` environment variable;
2. a `models` folder next to `VoxNexo.exe`, if it exists;
3. `%LOCALAPPDATA%\VoxNexo\models`.

Installer options:

```powershell
python scripts\install_translation_model.py --check                     # verify only, no network
python scripts\install_translation_model.py --models-dir D:\VoxNexo\models
python scripts\install_translation_model.py --source D:\copia-de-modelos  # copy Whisper and MiniSBD from a local folder
python scripts\install_translation_model.py --portable --models-dir D:\VoxNexo\models
```

- `--source` copies Whisper and `en.onnx` from a folder with the same structure (`whisper\distil-small.en\` and `minisbd\en.onnx`). The Argos package is still installed from the Argos index, with network access, if it is not installed yet.
- `--portable` also installs the Argos package in `<models folder>\argos-packages\`. This way, the whole models folder can be copied to another computer. When that folder exists, the application uses it automatically.

## How to run

From source, with the environment activated:

```powershell
python -m tradutor_ao_vivo
```

The `voxnexo` command is also available after the editable installation.

1. Open the English video, class, or talk.
2. Select the audio output used by the content.
3. Click **Iniciar tradução** (Start translation) and follow the original text and the translation.
4. Click **Parar** (Stop) when you finish.
5. To keep the session, click **Exportar Word** (Export Word) and choose the destination.

The interface labels are in Portuguese; the English names in parentheses are translations for reference.

To list the audio outputs visible to Windows:

```powershell
python scripts\list_audio_outputs.py
```

To verify the models without opening the interface:

```powershell
python -m tradutor_ao_vivo --check-resources --output resultado.txt
```

The exit code is 0 when everything is correct, 1 when a resource is missing or altered, and 2 for an unexpected error.

### Executable

To build `VoxNexo.exe`, see [CONTRIBUTING.md](CONTRIBUTING.md#build-do-executável) (in Portuguese). The executable does not include the models. The portable layout I validated is a single folder:

```text
VoxNexo\
├── VoxNexo.exe
├── models\                      # created with --portable --models-dir VoxNexo\models
│   ├── whisper\distil-small.en\
│   ├── minisbd\en.onnx
│   └── argos-packages\translate-en_pt-1_9\
├── THIRD-PARTY-NOTICES.md
└── README.md
```

The same source check works with the executable: `VoxNexo.exe --check-resources --output resultado.txt`. The executable is not ready for public distribution yet (see [Validation and known limitations](#validation-and-known-limitations)).

## Tests

```powershell
python -m pytest
python -m ruff check src tests scripts whisper_transcriber.py
python -m ruff format --check src tests scripts whisper_transcriber.py
```

CI runs the same commands on Windows, with Python 3.13, on every push and pull request. The integration tests use the real models and are disabled by default. To run them, install the models and set:

```powershell
$env:VOXNEXO_RUN_INTEGRATION = "1"
$env:VOXNEXO_MODELS_DIR = "<models folder>"
python -m pytest
```

## Validation and known limitations

What I validated in the current version:

- I ran the source code and `VoxNexo.exe` with network access blocked for the process (Windows AppContainer, without network permissions). Model verification, Whisper loading, translation, opening the interface, and the error messages for missing, incomplete, and altered models worked without network access, in all three possible locations of the models folder.
- I tested the transcription and translation flow with synthetic English speech recorded to a file.

Limitations:

- **Capture and real audio.** In the current version, WASAPI capture and use with real content have not been validated yet. I used an earlier version of the application, which downloaded the models on first run, for more than an hour with real content on Windows 11, from source and with the executable, but without formal measurements.
- **Not real time.** Results appear in small blocks, with a noticeable delay. In a measurement with a single synthetic speech sample, each 3 s window took about 5 s to process on the CPU. With the sliding window, some fragments appear repeated.
- **No drop notification.** When processing falls behind, windows are discarded without notice.
- **Fixed languages.** English → Portuguese only. Argos may produce European Portuguese, and short segments sound less natural.
- **Slow executable startup.** `VoxNexo.exe` (onefile, about 411 MB) extracts about 1.2 GB to the temporary folder at every start. The resource check took 35 to 58 s on the test computer.
- **Installer and signing.** The Inno Setup installer is configured (`packaging\windows\installer.iss`), but it has not been built or tested. The executable has no code signature.
- **Error messages.** Errors that are not related to models, such as an unavailable audio device, show the library's text, sometimes in English.
- **Model download.** The model installer's download path is covered by automated tests, but it has not been run end to end with the current version; I validated installation by local copy.
- **Public distribution.** The executable is not distributed. Before that, I need to define the project license and meet the obligations of the bundled licenses.

## Data and privacy

- Audio is read in memory and is not saved to a file.
- The original text and the translation stay in memory during the session. The `.docx` is created only when I ask for it, without encryption.
- The application has no account, telemetry, or disk logs.
- The application code opens no network connections. Only the model installer uses the network, by explicit action.

## Licensing and attributions

The license for the VoxNexo code is not defined yet, and the repository has no `LICENSE` file. The preference is AGPL-3.0, consistent with the `minisbd` dependency, which is AGPL-3.0.

The application uses third-party components and models with their own licenses, including:

- Whisper `distil-small.en`: MIT.
- OPUS-MT model in the Argos English → Portuguese package: CC BY 4.0, with attribution to Jörg Tiedemann and Santhosh Thottingal, "OPUS-MT — Building open translation services for the World", EAMT 2020.
- `minisbd`: AGPL-3.0.
- FFmpeg (through PyAV): LGPL-3.0 or later, with bundled codecs under other licenses, including GPL.
- Manrope font: SIL Open Font License 1.1.

The full list, with sources and open items, is in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) (in Portuguese).

## Documentation

The documents below are in Portuguese.

| Document | Content |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Components, flows, local models, offline behavior, and decisions |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development environment, tests, standards, and build |
| [docs/requirements.md](docs/requirements.md) | Functional and non-functional requirements |
| [docs/roadmap.md](docs/roadmap.md) | Next steps |
| [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) | Third-party licenses and attributions |
