# Avisos de terceiros

Este arquivo reúne as licenças e atribuições dos componentes de terceiros usados pelo VoxNexo. Consultei
os metadados dos pacotes, os arquivos de licença distribuídos com eles, as informações embutidas nas
bibliotecas nativas e as páginas oficiais dos projetos. **Não é parecer jurídico** e não reproduz os
textos integrais das licenças.

O inventário corresponde ao `VoxNexo.exe` gerado com PyInstaller 6.22.3 e Python 3.13.18 no Windows 11.
Outras versões das dependências podem trazer componentes e licenças diferentes.

As quatro camadas abaixo têm licenças independentes:

1. **Código do projeto** (`src/`, `scripts/`, `tests/`, `packaging/`): licença **não definida**.
2. **Dependências** (pacotes Python e bibliotecas nativas embutidas no executável).
3. **Modelos** (instalados fora do executável, na pasta de modelos).
4. **Dados de treinamento** dos modelos, quando identificáveis.

## 1. Código do projeto

O repositório ainda não tem `LICENSE`, e o `pyproject.toml` não declara licença. Minha preferência é a
AGPL-3.0, mas a decisão ainda não está tomada.

Pontos que considero para essa decisão (análise técnica, não jurídica):

- O `VoxNexo.exe` embute o `minisbd` (AGPL-3.0), importado pelo Argos Translate sempre que o aplicativo
  traduz. Distribuir o executável combina código AGPL-3.0 com o código do projeto.
- O executável também embute `libx264` e `libx265` (projetos GPL-2.0-ou-posterior, ver seção 2.3).
- As demais dependências identificadas são permissivas (MIT, BSD, Apache-2.0, ISC, PSF) ou copyleft
  fraco (MPL-2.0, LGPL), que em geral admitem combinação com uma obra AGPL-3.0. Isso é uma leitura
  geral das licenças, a confirmar em revisão.
- AGPL-3.0 para o projeto é coerente com essas dependências. Uma licença permissiva para o código do
  projeto continuaria possível para o código-fonte, mas não mudaria as obrigações de quem distribui o
  executável combinado.
- A titularidade de todo o código próprio precisa ser confirmada antes de licenciá-lo.

Por esses motivos, ainda não publiquei um `LICENSE`.

## 2. Dependências embutidas no executável

### 2.1 Componente com copyleft forte

**`minisbd` 0.9.5, GNU Affero General Public License v3.** Fontes: metadados do pacote
(`Classifier: GNU Affero General Public License v3`), `minisbd-0.9.5.dist-info/licenses/LICENSE` e a
seção "License" do repositório oficial (`github.com/LibreTranslate/MiniSBD`: "AGPLv3. Some code has
been originally modified from Stanza."). Os módulos em `minisbd/modules/` vêm do Stanza (Apache-2.0,
Copyright 2019 The Board of Trustees of The Leland Stanford Junior University; `CREDITS.txt` e
`LICENSE.txt` no pacote).

### 2.2 Pacotes Python embutidos

Lista obtida do conteúdo do `VoxNexo.exe` (módulos do arquivo PYZ e dados do CArchive), mapeados para
as distribuições instaladas. Licença conforme os metadados de cada pacote. Ferramentas de build e teste
(PyInstaller, pytest, pluggy, iniconfig, pefile, altgraph, pywin32-ctypes) foram excluídas do
executável no `.spec`.

| Pacote | Versão | Licença declarada nos metadados | Arquivo de licença no pacote | Observação |
| --- | --- | --- | --- | --- |
| annotated-doc | 0.0.7 | MIT | sim |  |
| annotated-types | 0.8.0 | MIT | sim |  |
| anyio | 4.16.0 | MIT | sim |  |
| argostranslate | 1.11.0 | MIT License | sim |  |
| av | 15.1.0 | BSD-3-Clause | sim | embute FFmpeg e codecs (ver seção própria) |
| blis | 1.3.4 | BSD | sim |  |
| catalogue | 2.0.10 | MIT | sim |  |
| certifi | 2026.11.20 | MPL-2.0 | sim | MPL-2.0 (copyleft por arquivo) |
| cffi | 2.1.1 | MIT-0 | sim |  |
| charset-normalizer | 3.5.3 | MIT | sim |  |
| click | 8.5.1 | BSD-3-Clause | sim |  |
| cloudpathlib | 0.26.0 | MIT License | sim |  |
| cloudpickle | 3.1.3 | BSD-3-Clause | sim |  |
| colorama | 0.4.6 | BSD License | sim |  |
| confection | 1.3.4 | MIT | sim |  |
| ctranslate2 | 4.9.5 | MIT | não | sem arquivo de licença na wheel; embute libiomp5md.dll e cudnn64_9.dll |
| cymem | 2.0.16 | MIT | sim |  |
| emoji | 2.16.0 | BSD License | sim |  |
| faster-whisper | 1.2.1 | MIT | sim |  |
| filelock | 4.7.0 | MIT | sim |  |
| fsspec | 2026.9.0 | BSD-3-Clause | sim |  |
| h11 | 0.16.0 | MIT | sim |  |
| hf-xet | 1.8.2 | Apache-2.0 | sim |  |
| httpcore2 | 2.18.2 | BSD-3-Clause | sim |  |
| httpx2 | 2.18.2 | BSD-3-Clause | sim |  |
| huggingface_hub | 2.8.0 | Apache-2.0 | sim |  |
| idna | 3.22 | BSD-3-Clause | sim |  |
| Jinja2 | 3.1.6 | BSD License | sim |  |
| joblib | 1.6.0 | BSD-3-Clause | sim |  |
| lxml | 6.2.1 | BSD-3-Clause | sim |  |
| markdown-it-py | 4.4.0 | MIT License | sim |  |
| MarkupSafe | 3.0.4 | BSD-3-Clause | sim |  |
| mdurl | 0.1.2 | MIT License | sim |  |
| minisbd | 0.9.5 | GNU AFFERO GENERAL PUBLIC LICENSE | sim | **AGPL-3.0 (copyleft forte)** |
| mpmath | 1.3.0 | BSD | sim |  |
| murmurhash | 1.0.16 | MIT | sim |  |
| networkx | 3.7 | BSD-3-Clause | sim |  |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | sim | expressão composta; OpenBLAS embutido |
| onnxruntime | 1.32.0 | MIT License | sim | ThirdPartyNotices.txt no pacote |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | sim |  |
| preshed | 3.0.16 | MIT | sim |  |
| protobuf | 7.37.1 | BSD-3-Clause | sim |  |
| pycparser | 3.12 | BSD-3-Clause | sim |  |
| pydantic | 2.14.4 | MIT | sim |  |
| pydantic_core | 2.50.5 | MIT | sim |  |
| Pygments | 2.21.1 | BSD-2-Clause | sim |  |
| pytest | 8.4.2 | MIT | sim | só o módulo `py` (shim) |
| python-docx | 1.2.0 | MIT | sim |  |
| PyYAML | 6.0.5 | MIT | sim |  |
| regex | 2026.12.25 | Apache-2.0 AND CNRI-Python | sim | expressão composta |
| requests | 2.34.2 | Apache-2.0 | sim |  |
| rich | 15.0.0 | MIT | sim |  |
| sacremoses | 0.1.1 | MIT License | sim |  |
| sentencepiece | 0.2.3 | Apache-2.0 | não |  |
| setuptools | 84.2.1 | MIT | sim |  |
| shellingham | 1.5.4 | ISC License | sim |  |
| smart_open | 10.0.6 | MIT | sim |  |
| SoundCard | 0.4.6 | BSD 3-clause | sim |  |
| spacy | 3.8.21 | MIT | sim |  |
| srsly | 2.5.6 | MIT | sim |  |
| stanza | 1.10.1 | Apache License 2.0 | sim |  |
| sympy | 1.14.0 | BSD | sim |  |
| thinc | 10.0.0 | MIT | sim |  |
| tokenizers | 0.23.3 | Apache Software License | não |  |
| torch | 2.16.0 | Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND Zlib | sim | expressão composta; DLLs nativas |
| tqdm | 4.70.2 | MPL-2.0 AND MIT | sim | inclui MPL-2.0 |
| truststore | 0.10.5 | MIT | sim |  |
| typer | 0.30.1 | MIT | sim |  |
| typing-inspection | 0.4.5 | MIT | sim |  |
| typing_extensions | 4.16.0 | PSF-2.0 | sim |  |
| urllib3 | 2.8.1 | MIT | sim |  |
| wasabi | 1.1.3 | MIT | sim |  |
| weasel | 1.1.0 | MIT | sim |  |
| wrapt | 2.5.2 | BSD-2-Clause | sim |  |

### 2.3 Bibliotecas nativas da wheel `av` (FFmpeg e codecs)

O código do `av` 15.1.0 é BSD-3-Clause. As DLLs do FFmpeg embutidas declaram, pelas funções
`avutil_license()`, `avcodec_license()`, `avformat_license()` e `swresample_license()`, **"LGPL version 3
or later"** (versões avutil 59.39.100, avcodec 61.19.101, avformat 61.7.100, swresample 5.3.100). A
configuração de compilação usa `--enable-version3`, sem `--enable-gpl`, e habilita `libx264` e `libx265`.

As demais DLLs de `av.libs` não trazem arquivo de licença na wheel. Licenças dos projetos de origem,
segundo as informações públicas desses projetos, **não verificadas nos binários**:

| Biblioteca | Licença do projeto de origem |
| --- | --- |
| `libx264`, `libx265` | **GPL-2.0-ou-posterior** |
| `libmp3lame` | LGPL-2.0-ou-posterior |
| `libtwolame` | LGPL-2.1-ou-posterior |
| `libgmp` | LGPL-3.0-ou-posterior ou GPL-2.0-ou-posterior |
| `libiconv` | LGPL-2.1-ou-posterior |
| `libsrt` | MPL-2.0 |
| `libopencore-amrnb`, `libopencore-amrwb` | Apache-2.0 |
| `libcrypto-1_1` (OpenSSL 1.1) | Licença OpenSSL e SSLeay |
| `libaom`, `libdav1d`, `libopenh264` | BSD-2-Clause (o `libaom` tem também licença de patentes da AOMedia) |
| `libSvtAv1Enc` | BSD-3-Clause-Clear (com licença de patentes da AOMedia) |
| `libvpx`, `libwebp`, `libsharpyuv`, `libwebpmux`, `libopus`, `libvorbis`, `libvorbisenc`, `libogg`, `libspeex` | BSD-3-Clause |
| `zlib1` | Zlib |
| `libstdc++-6`, `libgcc_s_seh-1` | GPL-3.0 com GCC Runtime Library Exception |
| `libwinpthread-1` | MIT e BSD (MinGW-w64) |

O VoxNexo usa o `av` só para reamostragem de áudio. Os codecs de vídeo vêm junto com a wheel.

### 2.4 Outras bibliotecas nativas

| Componente | Origem no executável | Licença | Fonte |
| --- | --- | --- | --- |
| Python 3.13.18 (`python313.dll`, módulos `.pyd`) | Runtime | PSF-2.0, com licenças de componentes (por exemplo bzip2) | `LICENSE.txt` da distribuição Python usada (445 linhas) |
| Tcl/Tk (`tcl86t.dll`, `tk86t.dll`) | Tkinter | Licença BSD do Tcl/Tk | `_tk_data/license.terms`, embutido no executável |
| OpenSSL 3 (`libssl-3-x64.dll`, `libcrypto-3-x64.dll`) | Runtime Python | Apache-2.0 (projeto de origem) | Não verificada no binário |
| `torch_cpu.dll`, `c10.dll`, `torch_python.dll` | `torch` | Expressão composta dos metadados (seção 2.2) | Metadados e `licenses/third_party/` do pacote |
| `ctranslate2.dll` | `ctranslate2` | MIT (metadados) | Sem arquivo de licença na wheel |
| `libiomp5md.dll` | `ctranslate2` e `torch` | Runtime OpenMP da Intel; **licença não verificada** | — |
| `cudnn64_9.dll` (266 KB) | `ctranslate2` | NVIDIA cuDNN; **licença não verificada** (nos meus testes, a inferência rodou na CPU) | — |
| `onnxruntime` | `onnxruntime` | MIT, com `ThirdPartyNotices.txt` | Arquivos do pacote |
| OpenBLAS (`libscipy_openblas64_`) | `numpy` | BSD-3-Clause (projeto de origem) | `numpy` declara expressão composta |
| `faster_whisper/assets/silero_vad_v6.onnx` | `faster-whisper` | Modelo Silero VAD, MIT (projeto de origem) | Não verificada no pacote |

### 2.5 Ferramentas de build

| Ferramenta | Licença | Fonte | Observação |
| --- | --- | --- | --- |
| PyInstaller 6.22.3 | GPL-2.0-ou-posterior com exceção que permite distribuir programas gerados | Metadados e `COPYING.txt` | Usado só para gerar o executável; o bootloader é embutido sob a exceção |
| pyinstaller-hooks-contrib 2026.11 | Apache-2.0 ou GPL-2.0 (classificadores) | Metadados | Só no build |
| UPX | Não instalado | — | `upx=True` no `.spec` não teve efeito |
| Inno Setup | Não instalado | — | Instalador não gerado |

## 3. Modelos (fora do executável)

| Modelo | Licença | Fonte | Observação |
| --- | --- | --- | --- |
| Whisper `distil-small.en`, conversão CTranslate2 `Systran/faster-distil-whisper-small.en`, revisão `ef77d905…` | MIT | Card de `distil-whisper/distil-small.en` ("inherits the MIT license from OpenAI's Whisper model") e card da conversão Systran | Pesos em FP16, convertidos com `ct2-transformers-converter` |
| Pacote Argos en→pt 1.9 (`translate-en_pt`) | CC BY 4.0 para o modelo OPUS-MT de origem | `README.md` dentro do pacote | **Exige atribuição**: Jörg Tiedemann e Santhosh Thottingal, "OPUS-MT — Building open translation services for the World", EAMT 2020, Lisboa |
| MiniSBD `en.onnx` (release v0.0.1) | Sem licença separada declarada para o modelo | README do MiniSBD | Conversão para ONNX dos modelos de tokenização do Stanza |
| Modelos do Stanza (origem do `en.onnx` e da pasta `stanza/` do pacote Argos) | Apache-2.0 | Card de `stanfordnlp/stanza-en` | O Stanza não é usado em execução |

## 4. Dados de treinamento

| Modelo | Dados | Licenças identificadas | Situação |
| --- | --- | --- | --- |
| Distil-Whisper `distil-small.en` | 9 conjuntos, 21.770 h, rotulados com Whisper large-v2 | Segundo o card: People's Speech CC-BY-SA-4.0, Common Voice 13 CC0-1.0, GigaSpeech Apache-2.0, Fisher LDC, LibriSpeech CC-BY-4.0, VoxPopuli CC0, TED-LIUM **CC-BY-NC-ND 3.0**, SwitchBoard LDC, AMI CC-BY-4.0 | Efeito das licenças dos dados sobre o modelo **não analisado** |
| Whisper original (OpenAI) | Não publicados | — | Não identificável |
| OPUS-MT en→pt | Corpora OPUS | Variadas | Não analisado |
| Stanza (tokenizador inglês) | Treebanks Universal Dependencies (por exemplo UD English-EWT, CC BY-SA 4.0) | — | Não analisado |

## 5. Fonte embutida

Manrope (fonte variável), SIL Open Font License 1.1, "Copyright 2018 The Manrope Project Authors".
O TTF e o `OFL.txt` estão em `src/tradutor_ao_vivo/assets/fonts/` e no executável.

## 6. Pendências antes de uma distribuição pública

1. Decisão da licença do projeto e revisão das obrigações da AGPL-3.0 (`minisbd`) e da GPL (`libx264`,
   `libx265`) para o executável combinado, incluindo a oferta de código-fonte correspondente.
2. Incluir com o executável os textos integrais das licenças e avisos exigidos. O `VoxNexo.exe` atual
   embute só 38 arquivos de licença dos pacotes; a maioria dos textos não acompanha o binário.
3. Confirmar nos binários as licenças das DLLs listadas em 2.3 e 2.4 (`libiomp5md.dll`, `cudnn64_9.dll`
   e as bibliotecas de `av.libs`), e avaliar excluir codecs que o VoxNexo não usa.
4. LGPL: avaliar se o formato onefile atende à exigência de permitir a substituição das bibliotecas
   LGPL; um build onedir facilita isso.
5. Dados de treinamento do Distil-Whisper (TED-LIUM CC-BY-NC-ND 3.0, dados LDC) e do Stanza.
6. Atribuição CC BY 4.0 do OPUS-MT em qualquer material que distribua o pacote Argos.
7. O índice do Argos não publica checksum nem licença do pacote; os hashes registrados no VoxNexo são
   os do pacote 1.9 que instalei e conferi.
