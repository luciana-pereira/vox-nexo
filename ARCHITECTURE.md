# Arquitetura do VoxNexo

Este documento descreve como organizei o VoxNexo: componentes, fluxos, gerenciamento dos modelos locais, comportamento offline e as decisões que orientam o projeto. Instalação e uso estão no [README](README.md).

## Visão geral

O VoxNexo é um aplicativo desktop local, sem servidor e sem conta de usuário. Ele tem três responsabilidades em execução (interface, sessão de tradução e captura) e um conjunto de recursos locais (os modelos) que são instalados e verificados fora do fluxo de uso.

```mermaid
flowchart TB
    subgraph App["Aplicativo (execução, sem rede)"]
        UI["app.py<br/>TranslatorApp (Tkinter)"]
        LT["live_translator.py<br/>LiveTranslator"]
        CAP["Thread de captura<br/>SoundCard / WASAPI loopback"]
        LR["local_resources.py<br/>localização e SHA-256"]
        WE["word_export.py<br/>.docx"]
        SC["selfcheck.py<br/>--check-resources"]
    end
    subgraph Setup["Instalação (separada, usa a rede)"]
        MI["model_installer.py<br/>scripts/install_translation_model.py"]
    end
    M[("Pasta de modelos<br/>Whisper, MiniSBD, pacote Argos")]
    UI -- "início e parada" --> LT
    LT -- "eventos (fila)" --> UI
    CAP -- "janelas de áudio (fila de 1)" --> LT
    LT --> LR
    SC --> LR
    LR -- "leitura e verificação" --> M
    MI -- "download ou cópia verificada" --> M
    UI --> WE
```

## Componentes

| Módulo | Responsabilidade |
| --- | --- |
| `src/tradutor_ao_vivo/app.py` | Janela Tkinter (`TranslatorApp`): lista as saídas de áudio, inicia e para a sessão, consome os eventos da sessão a cada 100 ms, mostra os resultados e chama a exportação. A função `main()` também atende a `--check-resources`. |
| `src/tradutor_ao_vivo/live_translator.py` | Sessão de tradução (`LiveTranslator`): prepara os recursos, carrega o Whisper (`load_whisper_model`), obtém o tradutor (`get_local_translation`), abre o loopback, monta janelas, transcreve, remove repetições (`remove_repeated_prefix`) e traduz. |
| `src/tradutor_ao_vivo/local_resources.py` | Ponto único de configuração dos modelos: resolve a pasta de modelos, guarda o manifesto com tamanho e SHA-256 de cada arquivo, verifica os recursos, prepara o MiniSBD dentro do pacote Argos e ativa o modo offline das bibliotecas. Não acessa a rede. |
| `src/tradutor_ao_vivo/selfcheck.py` | Autoverificação sem interface: confere os recursos, carrega o Whisper e traduz uma frase de teste. |
| `src/tradutor_ao_vivo/model_installer.py` | Instalação dos modelos por download HTTPS ou cópia local, com verificação de cada arquivo. É o único módulo que baixa algo, e o aplicativo não o importa. |
| `src/tradutor_ao_vivo/word_export.py` | Gera o `.docx` com título, data, saída de áudio e tabela com horário, original e tradução. |
| `scripts/install_translation_model.py` | Ponto de entrada do instalador de modelos. |
| `scripts/list_audio_outputs.py` | Lista as saídas de áudio visíveis ao Windows. |
| `whisper_transcriber.py` | Mantém o comando de inicialização antigo, chamando `app.main()`. |
| `packaging/windows/` | Configuração do PyInstaller (`tradutor_ao_vivo.spec`) e do Inno Setup (`installer.iss`). |

## Concorrência

O aplicativo usa três threads:

1. **Principal (Tkinter).** Desenha a interface e lê a fila de eventos a cada 100 ms. Só ela altera widgets.
2. **Sessão (`LiveTranslator._run`).** Verifica e carrega os modelos, recebe as janelas de áudio, transcreve e traduz. Envia eventos `status`, `result`, `error` e `stopped` para a interface.
3. **Captura (`_capture_windows`).** Grava blocos de 0,25 s do loopback, converte para mono e entrega janelas à sessão.

Entre a captura e a sessão uso uma fila de uma posição. Quando ela está cheia, a janela antiga é descartada e a nova entra no lugar. Assim o atraso não cresce sem limite quando a inferência é mais lenta que a captura.

## Fluxo de transcrição

1. A sessão abre o loopback da saída escolhida com `get_microphone(..., include_loopback=True)` e recusa a fonte se ela não for um loopback.
2. A captura tenta 48.000, 44.100 e 16.000 Hz, nessa ordem, e usa até dois canais, convertidos para mono.
3. A cada 3 s acumulados, a captura entrega uma janela e mantém os últimos 2 s. Depois da primeira janela, uma nova sai a cada 1 s de áudio novo.
4. A sessão reamostra a janela para 16 kHz com o PyAV.
5. O Whisper transcreve com `language="en"`, `beam_size=3`, filtro de voz (VAD, silêncio mínimo de 400 ms) e sem condicionar ao texto anterior.
6. `remove_repeated_prefix` compara o início do texto atual com o fim do anterior, palavra por palavra, sem pontuação e sem diferenciar maiúsculas, e remove a parte repetida.

## Integração com o Whisper

- Modelo: `distil-small.en` convertido para CTranslate2 (`Systran/faster-distil-whisper-small.en`, revisão fixa).
- Carregamento: `WhisperModel(<diretório local>, compute_type="int8", local_files_only=True)`. O aplicativo passa sempre um diretório já verificado e nunca um identificador remoto. Se o diretório não existe, a sessão falha com uma mensagem em português em vez de tentar baixar o modelo.
- O dispositivo de inferência fica no padrão do faster-whisper (`device="auto"`). Nos computadores em que testei, a inferência rodou na CPU.

## Fluxo de tradução

1. Antes da captura, a sessão obtém o tradutor inglês → português do Argos e traduz a palavra "Ready." para carregar o segmentador e o modelo. Uma falha aparece antes de a captura começar.
2. Para cada texto novo, o Argos divide o texto em sentenças com o MiniSBD e traduz com o modelo OPUS-MT do pacote 1.9.
3. O resultado vai para a interface com o horário relativo ao início da sessão.

## Integração com o Argos Translate e o MiniSBD

O Argos Translate 1.11 pode segmentar sentenças com o Stanza ou com o MiniSBD. Escolhi o MiniSBD porque os modelos legados do Stanza não carregam com o PyTorch 2.16 e porque o Stanza consulta a rede ao criar o pipeline. O MiniSBD usa um modelo ONNX pequeno (`en.onnx`, 188 KB) executado pelo ONNX Runtime.

Para garantir essa escolha:

- `ARGOS_CHUNK_TYPE=MINISBD` é definido antes de importar o Argos.
- `get_local_translation` recusa a tradução se o Argos não estiver configurado para o MiniSBD ou se escolher outro segmentador. O Stanza nunca é usado como alternativa.
- O `en.onnx` verificado é colocado em `<pacote Argos>\minisbd\en.onnx`, onde o Argos o procura. A pasta não pode conter outros arquivos `.onnx`, porque o Argos usaria o primeiro que encontrasse.

## Gerenciamento de modelos locais

### Pasta de modelos

`local_resources.models_root()` resolve a pasta sempre na mesma ordem:

1. `VOXNEXO_MODELS_DIR`, para desenvolvimento, testes ou instalação portátil;
2. pasta `models` ao lado do executável empacotado, se existir;
3. `%LOCALAPPDATA%\VoxNexo\models`.

```text
<pasta de modelos>\
├── whisper\distil-small.en\     config.json, model.bin, preprocessor_config.json,
│                                tokenizer.json, vocabulary.json
├── minisbd\en.onnx              cópia verificada, origem do arquivo no pacote Argos
└── argos-packages\              opcional (modo portátil)
    └── translate-en_pt-1_9\
```

Sem o modo portátil, o pacote Argos fica no diretório de dados do próprio Argos. Se `<pasta de modelos>\argos-packages` existir e `ARGOS_PACKAGES_DIR` não estiver definida, o aplicativo aponta o Argos para essa pasta.

### Verificação de integridade

O manifesto em `local_resources.py` registra nome, tamanho e SHA-256 de cada arquivo: os 5 do Whisper, o `en.onnx` e os 5 arquivos principais do pacote Argos. `prepare_local_resources()` roda antes de cada sessão e da autoverificação, nesta ordem:

1. Whisper: todos os arquivos presentes e com tamanho e hash corretos.
2. Pacote Argos inglês → português: instalado e com os arquivos conferidos.
3. MiniSBD: se o `en.onnx` já está no pacote, é verificado (uma cópia alterada é recusada, não substituída); se falta, é copiado da pasta de modelos depois de verificar a origem, por meio de um arquivo temporário conferido antes da troca.

O tamanho é conferido antes do hash para descartar rapidamente um arquivo claramente errado. Cada falha gera uma `ResourceError` com um tipo (ausente, incompleto, corrompido ou segmentador inválido) e uma mensagem em português sem caminhos absolutos. A interface mostra essa mensagem num diálogo com o título "Modelos locais indisponíveis".

Os hashes do Whisper e do `en.onnx` vêm das fontes oficiais (Hugging Face e release do GitHub). O índice do Argos não publica checksum, então registrei os hashes do pacote 1.9 que instalei e conferi.

### Instalação separada

`model_installer.py` só roda por `scripts/install_translation_model.py`. Ele:

- baixa por HTTPS (outros esquemas são recusados) ou copia de uma pasta local (`--source`) o Whisper, da revisão fixa no Hugging Face, e o `en.onnx`, da release v0.0.1 do MiniSBD;
- grava cada arquivo em um temporário, confere tamanho e SHA-256 e só então o move para o destino; arquivo que não confere é descartado;
- instala o pacote Argos pelo índice do Argos, se ainda não estiver instalado;
- termina com a mesma verificação usada pelo aplicativo;
- com `--check`, só verifica, sem rede.

## Comportamento offline

Depois da instalação dos modelos, o aplicativo funciona sem rede:

- O código do aplicativo não abre conexões. Um teste automatizado falha se os módulos de execução passarem a conter código de download.
- Antes de importar as bibliotecas, `apply_offline_environment()` define `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` e `ARGOS_CHUNK_TYPE=MINISBD`. Isso é uma proteção adicional; a garantia principal vem de carregar o Whisper por diretório local e de verificar os arquivos antes do uso.
- Recurso ausente ou alterado interrompe a sessão com uma mensagem. Nada é baixado para corrigir.

Validei esse comportamento executando o código-fonte e o `VoxNexo.exe` em um AppContainer do Windows sem permissões de rede, com controles que confirmaram a rede bloqueada dentro do container e disponível fora dele. A captura WASAPI ainda não foi validada nessa condição.

## Privacidade e segurança

- Só a saída de áudio escolhida é capturada, e nenhum microfone é aberto. O loopback captura tudo o que essa saída reproduz, inclusive sons de outros programas.
- O áudio fica em buffers NumPy em memória e não é gravado.
- Texto original e tradução ficam em memória. O `.docx` só é criado por ação do usuário e não é criptografado.
- Não há conta, autenticação, telemetria nem logs em disco.
- As dependências Python são declaradas por faixas de versão, sem arquivo de lock nem verificação de hash. Os modelos, por outro lado, são verificados por SHA-256 na instalação e a cada uso.

## Empacotamento

`packaging/windows/tradutor_ao_vivo.spec` gera um `VoxNexo.exe` onefile, sem console, com a fonte Manrope e sua licença. A análise de imports inclui `minisbd`, `onnxruntime`, `argostranslate`, `faster_whisper`, `ctranslate2`, `torch`, `stanza` e `spacy`. Os três últimos entram porque são importados ao carregar o Argos, mesmo sem uso do Stanza. A lista `excludes` retira do executável ferramentas de build e teste que a análise arrastava por imports opcionais. O instalador de modelos não entra no executável.

O executável gerado com PyInstaller 6.22.3 tem cerca de 411 MB e não inclui os modelos. Por ser onefile, ele extrai cerca de 1,2 GB para a pasta temporária a cada início, o que deixa a partida lenta. `packaging/windows/installer.iss` define um instalador por usuário, sem privilégios de administrador, em `%LOCALAPPDATA%\Programs\VoxNexo`; ele ainda não foi gerado nem testado.

## Decisões de arquitetura

| Decisão | Motivo | Consequência |
| --- | --- | --- |
| Capturar só o áudio de reprodução, por WASAPI loopback | Transcrever o conteúdo reproduzido sem captar conversas pelo microfone | Funciona só no Windows; a fonte é escolhida pelo usuário |
| Processar transcrição e tradução localmente | Manter áudio e texto no computador e dispensar chaves de API | Usa a CPU do computador; os modelos precisam ser instalados antes |
| Modelos fora do executável, instalados e verificados por SHA-256 | Executável menor, recursos auditáveis e funcionamento sem rede | Exige um passo de instalação separado |
| MiniSBD no lugar do Stanza | Compatibilidade com o PyTorch atual e nenhuma consulta de rede | Dependência AGPL-3.0 |
| Fila de uma posição entre captura e sessão | Priorizar o áudio recente e evitar atraso crescente | Janelas podem ser descartadas sob carga, sem aviso |
| Janelas de 3 s com 2 s de sobreposição | Preservar a continuidade da fala e reduzir cortes entre janelas | Cada janela reprocessa 2 s; a remoção por palavra pode apagar uma repetição legítima na fronteira |
| Idiomas fixos (inglês → português) com `distil-small.en` | Atender ao caso de uso com um modelo leve | Outros idiomas exigem mudar o código |
| Seleção explícita da saída de áudio | Evitar capturar a fonte errada | A lista é lida na abertura; uma saída conectada depois exige reabrir o aplicativo |
| Exportação `.docx` só por ação do usuário | Dar controle sobre a criação de arquivos com conteúdo da sessão | O usuário escolhe o destino a cada exportação |

## Estrutura de diretórios

```text
vox-nexo/
├── src/tradutor_ao_vivo/       # pacote do aplicativo
│   ├── app.py
│   ├── live_translator.py
│   ├── local_resources.py
│   ├── model_installer.py
│   ├── selfcheck.py
│   ├── word_export.py
│   └── assets/fonts/           # Manrope e OFL.txt
├── tests/                      # testes unitários e de integração opcional
├── scripts/                    # instalador de modelos, lista de saídas e build
├── packaging/windows/          # PyInstaller e Inno Setup
├── docs/                       # requisitos e roadmap
├── .github/workflows/ci.yml    # CI no Windows
├── pyproject.toml              # metadados, dependências e ferramentas
└── whisper_transcriber.py      # comando de inicialização antigo
```
