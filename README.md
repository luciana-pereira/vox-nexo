# VoxNexo

Português | [English](README.en.md)

O VoxNexo é um aplicativo desktop para Windows que captura o áudio reproduzido pelo computador, transcreve a fala em inglês e mostra a tradução para português. Todo o processamento acontece no próprio computador: o aplicativo não abre o microfone, não grava o áudio em arquivo e não envia áudio nem texto a serviços externos.

O projeto é um protótipo funcional, versão 1.0.0.

## Objetivo

Desenvolvi o VoxNexo para acompanhar aulas, cursos, palestras e vídeos em inglês sem depender das legendas oferecidas pelo conteúdo. O público que tenho em mente são profissionais que estudam ou trabalham com material em inglês e preferem ler em português.

## O problema

Muito conteúdo em inglês não tem legenda, ou tem legenda só em inglês. Os serviços de tradução em tempo real costumam enviar o áudio para a nuvem, exigir uma conta e funcionar só dentro de um programa específico. Eu queria uma ferramenta que:

- funcionasse com qualquer programa que reproduz som no Windows (navegador, player, plataforma de cursos);
- mantivesse o áudio e o texto no computador;
- continuasse funcionando sem internet depois da instalação.

## Funcionalidades

- Lista as saídas de áudio do Windows e captura só a saída que eu escolho, por WASAPI loopback. Nenhum microfone é aberto.
- Transcreve a fala em inglês com o Whisper `distil-small.en`, executado localmente pelo `faster-whisper`.
- Traduz cada trecho novo para português com o Argos Translate, também localmente, com segmentação de sentenças pelo MiniSBD.
- Usa janelas de áudio de 3 s com 2 s de sobreposição e remove do texto o trecho que já apareceu na janela anterior.
- Mostra, para cada trecho, o horário relativo ao início da sessão, o texto original e a tradução, além do estado da sessão e da contagem de trechos.
- Exporta a sessão para um documento Word (`.docx`) somente quando eu peço e no destino que eu escolho.
- Verifica os modelos locais por SHA-256 antes de cada sessão. Se um modelo falta, está incompleto ou foi alterado, a sessão não inicia, e a mensagem de erro aparece em português.
- Oferece uma autoverificação sem interface (`--check-resources`) que confere os modelos, carrega o Whisper e traduz uma frase de teste.

## Tecnologias

| Área | Tecnologia |
| --- | --- |
| Linguagem | Python 3.13 |
| Interface | Tkinter, com a fonte Manrope embutida |
| Captura de áudio | SoundCard (WASAPI loopback) |
| Reamostragem | PyAV e NumPy |
| Transcrição | faster-whisper (CTranslate2) com o modelo `distil-small.en` |
| Tradução | Argos Translate, pacote inglês → português 1.9 |
| Segmentação de sentenças | MiniSBD (modelo ONNX executado pelo ONNX Runtime) |
| Exportação | python-docx |
| Qualidade | pytest, Ruff e GitHub Actions (Windows, Python 3.13) |
| Empacotamento | PyInstaller (executável) e Inno Setup (instalador, configurado mas ainda não testado) |

## Arquitetura resumida

Organizei o aplicativo em três camadas que rodam em threads separadas:

- **Interface** (`app.py`): janela Tkinter, seleção da saída, botões e exibição dos resultados.
- **Sessão de tradução** (`live_translator.py`): verifica e carrega os modelos, recebe janelas de áudio, transcreve, remove repetições e traduz.
- **Captura** (thread interna da sessão): lê o loopback e monta as janelas de áudio.

A comunicação entre as camadas é feita por filas. Um módulo separado (`local_resources.py`) localiza e verifica os modelos, e a instalação dos modelos (`model_installer.py`) fica fora do aplicativo. Os detalhes estão em [ARCHITECTURE.md](ARCHITECTURE.md).

## Fluxo de funcionamento

```mermaid
flowchart LR
    A[Vídeo, aula ou palestra] --> B[Saída de áudio escolhida]
    B --> C[WASAPI loopback]
    C --> D[Janelas de 3 s<br/>fila de uma posição]
    D --> E[Whisper distil-small.en]
    E --> F[Remoção do texto repetido]
    F --> G[Argos Translate + MiniSBD]
    G --> H[Interface]
    H -. ação do usuário .-> I[Exportação .docx]
```

1. Escolho a saída de áudio e clico em **Iniciar tradução**.
2. O aplicativo verifica os modelos locais, carrega o Whisper e prepara o tradutor antes de começar a capturar.
3. A captura converte o áudio para mono e monta uma janela de 3 s a cada 1 s de áudio novo.
4. Cada janela é reamostrada para 16 kHz e transcrita. O texto que repete o fim da janela anterior é removido.
5. O texto novo é traduzido e aparece na tela com o horário relativo.
6. Se a transcrição não acompanhar a captura, a janela mais antiga é descartada para priorizar o áudio recente.

## Requisitos de ambiente

- Windows com uma saída de áudio ativa. Testei no Windows 11; o Windows 10 não foi testado.
- Python 3.13 para executar a partir do código-fonte.
- Cerca de 420 MB livres para os modelos locais.
- Acesso à internet somente para instalar as dependências e os modelos. Depois disso, o aplicativo funciona sem rede.
- Inno Setup 6, apenas para gerar o instalador.

## Instalação

No PowerShell, na raiz do projeto:

```powershell
py -3.13 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

No CMD, ative o ambiente com `.venv\Scripts\activate.bat`. O extra `dev` instala pytest e Ruff; o extra `build` instala o PyInstaller.

## Modelos locais

O aplicativo só usa modelos já instalados e verificados. Ele nunca baixa nada durante o uso. A instalação é um passo separado:

```powershell
python scripts\install_translation_model.py
```

| Recurso | Origem | Local de instalação |
| --- | --- | --- |
| Whisper `distil-small.en` (5 arquivos, 336 MB) | `Systran/faster-distil-whisper-small.en` no Hugging Face, revisão fixa `ef77d905…` | `<pasta de modelos>\whisper\distil-small.en\` |
| MiniSBD `en.onnx` (188 KB) | Release v0.0.1 do MiniSBD no GitHub | `<pasta de modelos>\minisbd\en.onnx`, copiado depois para dentro do pacote Argos |
| Pacote Argos inglês → português 1.9 (82 MB) | Índice de pacotes do Argos Translate | Diretório de dados do Argos, ou `<pasta de modelos>\argos-packages\` no modo portátil |

O instalador baixa cada arquivo por HTTPS para um arquivo temporário, confere o tamanho e o SHA-256 e só então o coloca no destino. Arquivos que não conferem são descartados.

A `<pasta de modelos>` é resolvida nesta ordem:

1. variável de ambiente `VOXNEXO_MODELS_DIR`;
2. pasta `models` ao lado do `VoxNexo.exe`, se existir;
3. `%LOCALAPPDATA%\VoxNexo\models`.

Opções do instalador:

```powershell
python scripts\install_translation_model.py --check                     # só verifica, sem rede
python scripts\install_translation_model.py --models-dir D:\VoxNexo\models
python scripts\install_translation_model.py --source D:\copia-de-modelos  # copia Whisper e MiniSBD de uma pasta local
python scripts\install_translation_model.py --portable --models-dir D:\VoxNexo\models
```

- `--source` copia o Whisper e o `en.onnx` de uma pasta com a mesma estrutura (`whisper\distil-small.en\` e `minisbd\en.onnx`). O pacote Argos continua sendo instalado pelo índice do Argos, com rede, se ainda não estiver instalado.
- `--portable` instala também o pacote Argos em `<pasta de modelos>\argos-packages\`. Assim, a pasta de modelos inteira pode ser copiada para outro computador. Quando essa pasta existe, o aplicativo passa a usá-la automaticamente.

## Como executar

A partir do código-fonte, com o ambiente ativado:

```powershell
python -m tradutor_ao_vivo
```

O comando `voxnexo` também fica disponível após a instalação editável.

1. Abra o vídeo, a aula ou a palestra em inglês.
2. Selecione a saída de áudio usada pelo conteúdo.
3. Clique em **Iniciar tradução** e acompanhe o original e a tradução.
4. Clique em **Parar** ao terminar.
5. Se quiser guardar a sessão, clique em **Exportar Word** e escolha o destino.

Para listar as saídas de áudio visíveis ao Windows:

```powershell
python scripts\list_audio_outputs.py
```

Para verificar os modelos sem abrir a interface:

```powershell
python -m tradutor_ao_vivo --check-resources --output resultado.txt
```

O código de saída é 0 quando tudo está correto, 1 quando um recurso está ausente ou alterado e 2 em caso de erro inesperado.

### Executável

Para gerar o `VoxNexo.exe`, veja [CONTRIBUTING.md](CONTRIBUTING.md#build-do-executável). O executável não inclui os modelos. A estrutura portátil que validei é uma pasta única:

```text
VoxNexo\
├── VoxNexo.exe
├── models\                      # criada com --portable --models-dir VoxNexo\models
│   ├── whisper\distil-small.en\
│   ├── minisbd\en.onnx
│   └── argos-packages\translate-en_pt-1_9\
├── THIRD-PARTY-NOTICES.md
└── README.md
```

O mesmo teste do código-fonte funciona no executável: `VoxNexo.exe --check-resources --output resultado.txt`. O executável ainda não está pronto para distribuição pública (veja [Validação e limitações conhecidas](#validação-e-limitações-conhecidas)).

## Testes

```powershell
python -m pytest
python -m ruff check src tests scripts whisper_transcriber.py
python -m ruff format --check src tests scripts whisper_transcriber.py
```

A CI executa os mesmos comandos no Windows, com Python 3.13, a cada push e pull request. Os testes de integração usam os modelos reais e ficam desativados por padrão. Para executá-los, instale os modelos e defina:

```powershell
$env:VOXNEXO_RUN_INTEGRATION = "1"
$env:VOXNEXO_MODELS_DIR = "<pasta de modelos>"
python -m pytest
```

## Validação e limitações conhecidas

O que validei na versão atual:

- Executei o código-fonte e o `VoxNexo.exe` com o acesso à rede bloqueado para o processo (AppContainer do Windows, sem permissões de rede). A verificação dos modelos, a carga do Whisper, a tradução, a abertura da interface e as mensagens de erro para modelos ausentes, incompletos e alterados funcionaram sem rede, nos três locais possíveis da pasta de modelos.
- Testei o fluxo de transcrição e tradução com fala sintética em inglês gravada em arquivo.

Limitações:

- **Captura e áudio real.** Na versão atual, a captura WASAPI e o uso com conteúdo real ainda não foram validados. Usei uma versão anterior do aplicativo, que baixava os modelos na primeira execução, por mais de uma hora com conteúdo real no Windows 11, pelo código-fonte e pelo executável, mas sem medições formais.
- **Não é tempo real.** Os resultados aparecem em pequenos blocos, com atraso perceptível. Em uma medição com uma única amostra de fala sintética, cada janela de 3 s levou cerca de 5 s para ser processada em CPU. Com a janela deslizante, alguns fragmentos aparecem repetidos.
- **Sem aviso de descarte.** Quando o processamento atrasa, janelas são descartadas sem aviso.
- **Idiomas fixos.** Só inglês → português. O Argos pode produzir português europeu, e trechos curtos ficam menos naturais.
- **Partida lenta do executável.** O `VoxNexo.exe` (onefile, cerca de 411 MB) extrai cerca de 1,2 GB para a pasta temporária a cada início. A verificação de recursos levou de 35 a 58 s no computador de teste.
- **Instalador e assinatura.** O instalador Inno Setup está configurado (`packaging\windows\installer.iss`), mas não foi gerado nem testado. O executável não tem assinatura de código.
- **Mensagens de erro.** Erros que não são de modelo, como um dispositivo de áudio indisponível, mostram o texto da biblioteca, às vezes em inglês.
- **Download dos modelos.** O caminho de download do instalador de modelos é coberto por testes automatizados, mas não foi executado de ponta a ponta com a versão atual; validei a instalação por cópia local.
- **Distribuição pública.** O executável não é distribuído. Antes disso, preciso definir a licença do projeto e cumprir as obrigações das licenças embutidas.

## Dados e privacidade

- O áudio é lido em memória e não é gravado em arquivo.
- O texto original e a tradução ficam em memória durante a sessão. O `.docx` só é criado quando eu peço, sem criptografia.
- O aplicativo não tem conta, telemetria nem logs em disco.
- O código do aplicativo não abre conexões de rede. Só o instalador de modelos usa a rede, por ação explícita.

## Licenciamento e atribuições

A licença do código do VoxNexo ainda não está definida, e o repositório não tem arquivo `LICENSE`. A preferência é a AGPL-3.0, coerente com a dependência `minisbd`, que é AGPL-3.0.

O aplicativo usa componentes e modelos de terceiros com licenças próprias, entre eles:

- Whisper `distil-small.en`: MIT.
- Modelo OPUS-MT do pacote Argos inglês → português: CC BY 4.0, com atribuição a Jörg Tiedemann e Santhosh Thottingal, "OPUS-MT — Building open translation services for the World", EAMT 2020.
- `minisbd`: AGPL-3.0.
- FFmpeg (via PyAV): LGPL-3.0 ou posterior, com codecs embutidos sob outras licenças, incluindo GPL.
- Fonte Manrope: SIL Open Font License 1.1.

A lista completa, com fontes e pendências, está em [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Documentação

| Documento | Conteúdo |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Componentes, fluxos, modelos locais, comportamento offline e decisões |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Ambiente de desenvolvimento, testes, padrões e build |
| [docs/requirements.md](docs/requirements.md) | Requisitos funcionais e não funcionais |
| [docs/roadmap.md](docs/roadmap.md) | Próximos passos |
| [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) | Licenças e atribuições de terceiros |
