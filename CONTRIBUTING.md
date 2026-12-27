# Contribuição

Este guia descreve como preparo o ambiente de desenvolvimento do VoxNexo, como executo as verificações e quais padrões sigo. A visão do produto está no [README](README.md) e a organização interna em [ARCHITECTURE.md](ARCHITECTURE.md).

## Requisitos

- Windows (a captura usa WASAPI e a interface carrega a fonte pela API do Windows).
- Python 3.13.
- Git.
- Para os testes de integração: os modelos locais instalados (README, seção "Modelos locais").
- Para gerar o instalador: Inno Setup 6.

Os testes unitários não dependem de dispositivos de áudio nem de modelos.

## Configuração do ambiente

No PowerShell, na raiz do projeto:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

No CMD, ative com `.venv\Scripts\activate.bat`. O `pyproject.toml` é a fonte única de metadados, dependências e configuração do pytest e do Ruff:

- dependências de execução: `[project].dependencies`;
- ferramentas de desenvolvimento (pytest, Ruff): extra `dev`;
- PyInstaller: extra `build`.

Para instalar os modelos locais e executar o aplicativo:

```powershell
python scripts\install_translation_model.py
python -m tradutor_ao_vivo
```

## Testes e verificações

Antes de cada mudança, executo:

```powershell
python -m pytest
python -m ruff check src tests scripts whisper_transcriber.py
python -m ruff format --check src tests scripts whisper_transcriber.py
```

O GitHub Actions (`.github/workflows/ci.yml`) roda os mesmos comandos no Windows com Python 3.13 em cada push e pull request.

Os testes de `tests/test_local_models_integration.py` usam os modelos reais e só rodam quando a variável `VOXNEXO_RUN_INTEGRATION` vale `1`:

```powershell
$env:VOXNEXO_RUN_INTEGRATION = "1"
$env:VOXNEXO_MODELS_DIR = "<pasta de modelos>"
python -m pytest
```

| Arquivo | O que cobre |
| --- | --- |
| `tests/test_live_translator.py` | Remoção do texto repetido entre janelas |
| `tests/test_live_translator_local.py` | Carga local do Whisper, exigência do MiniSBD, recusa do Stanza, erros de modelo na sessão |
| `tests/test_local_resources.py` | Pasta de modelos, manifesto SHA-256, recursos ausentes e alterados, modo offline, ausência de rede e de código de download nos módulos de execução |
| `tests/test_model_installer.py` | Download só por HTTPS, descarte de arquivos inválidos, instalação por cópia, modo portátil e `--check` |
| `tests/test_selfcheck.py` | `--check-resources`, códigos de saída e funcionamento sem console |
| `tests/test_word_export.py` | Conteúdo do `.docx` exportado |
| `tests/test_local_models_integration.py` | Integração opcional com os modelos reais |

Ainda não há testes automatizados para a captura loopback, a reamostragem, a interface Tkinter e o empacotamento.

## Padrões de código

- Código do aplicativo em `src/tradutor_ao_vivo/`, testes em `tests/`, utilitários em `scripts/` e empacotamento em `packaging/`.
- Estilo verificado pelo Ruff (regras `E`, `F` e `I`, linhas de até 100 caracteres, alvo Python 3.13).
- Arquivos em UTF-8 com CRLF no working tree, conforme `.editorconfig` e `.gitattributes`.
- Testes determinísticos, sem capturar áudio real e sem acessar a rede.
- Mensagens para o usuário em português e sem caminhos absolutos.
- O aplicativo não baixa nada em execução. Locais, hashes e mensagens dos modelos ficam em `local_resources.py`; o download fica só em `model_installer.py`. O teste `test_runtime_modules_contain_no_download_code` protege essa regra.
- Nenhum microfone é aberto: a captura usa só o loopback da saída escolhida.
- Ao trocar um modelo, atualizo o manifesto (nome, tamanho e SHA-256) em `local_resources.py` e os testes correspondentes.
- A identidade visual usa navy, blue, cyan e superfícies claras, com a fonte Manrope embutida.

Não versionar áudio, credenciais, documentos de sessão, modelos nem artefatos de `build/` e `dist/`; o `.gitignore` já cobre esses casos.

## Processo de contribuição

1. Crie uma branch a partir de `master`.
2. Faça mudanças pequenas e focadas, com testes para o comportamento novo ou alterado.
3. Execute os testes e as verificações do Ruff.
4. Atualize o `README.md` e o `ARCHITECTURE.md` quando mudar fluxos de uso ou fronteiras entre componentes, e o `THIRD-PARTY-NOTICES.md` quando incluir ou trocar uma dependência ou um modelo.
5. Abra um pull request descrevendo a mudança e como ela foi verificada. A CI precisa passar.

## Build do executável

O script completo cria `.venv`, instala os extras `build` e `dev`, roda os testes e o Ruff, gera `dist\VoxNexo.exe` e chama o Inno Setup para gerar `dist\installer\Setup_VoxNexo.exe`:

```powershell
scripts\build_windows.bat
```

Sem o Inno Setup instalado, o script termina com erro depois de gerar o executável. O instalador ainda não foi testado.

Para gerar só o executável, uso um ambiente separado com as dependências do projeto e `pyinstaller>=6.22,<7` e executo, na raiz do projeto:

```powershell
python -m PyInstaller --clean --noconfirm --distpath dist --workpath build\pyinstaller packaging\windows\tradutor_ao_vivo.spec
dist\VoxNexo.exe --check-resources --output resultado.txt
```

O `VoxNexo.exe` é gerado sem console, então o resultado de `--check-resources` fica no arquivo indicado em `--output`. O código de saída é 0 quando os modelos locais estão presentes e íntegros. O executável não inclui os modelos: veja a estrutura portátil no README.
