# Requisitos

Este documento descreve o comportamento esperado do VoxNexo. Cada requisito indica a situação atual:

- **Implementado e testado:** o comportamento existe e é coberto por testes automatizados ou foi validado em execução.
- **Implementado:** o comportamento existe no código, mas ainda não tem teste automatizado nem validação registrada.
- **Parcial:** parte do requisito está validada; o restante está descrito na coluna de situação.
- **Pendente:** ainda não atendido.

## Público e cenários

O público principal são profissionais que acompanham conteúdo em inglês. O uso principal é assistir a aulas, cursos, palestras e vídeos sem depender de legendas. Reuniões profissionais são um cenário possível, ainda não validado.

## Requisitos funcionais

| ID | Requisito | Situação |
| --- | --- | --- |
| RF-01 | Listar as saídas de áudio do Windows e permitir escolher uma. A saída padrão vem pré-selecionada. | Implementado |
| RF-02 | Capturar o áudio reproduzido pela saída escolhida por WASAPI loopback, recusando fontes que não sejam loopback. | Implementado. Não validado na versão atual com captura real |
| RF-03 | Tentar abrir o loopback em 48.000, 44.100 e 16.000 Hz, nessa ordem, e informar os erros se nenhuma taxa funcionar. | Implementado |
| RF-04 | Transcrever fala em inglês com o Whisper `distil-small.en`, carregado de um diretório local verificado por SHA-256, nunca por identificador remoto. | Implementado e testado (testes automatizados e fala sintética em arquivo; áudio real pendente) |
| RF-05 | Remover do texto de cada janela o trecho já reconhecido no fim da janela anterior. | Implementado e testado |
| RF-06 | Traduzir o texto novo de inglês para português com o Argos Translate, com segmentação de sentenças pelo MiniSBD, sem recorrer ao Stanza. | Implementado e testado |
| RF-07 | Usar somente o pacote Argos inglês → português já instalado e verificado. A instalação dos modelos é um passo explícito, nunca feito durante o uso. | Implementado e testado |
| RF-08 | Iniciar e parar a sessão pela interface. | Implementado |
| RF-09 | Exibir o estado da sessão e, para cada trecho, o horário relativo, o texto original e a tradução, com a contagem de trechos. | Implementado |
| RF-10 | Exportar a sessão para `.docx` somente após ação do usuário, no destino escolhido. | Implementado e testado |
| RF-11 | Informar erro quando não há saída de áudio, quando a sessão falha e quando os modelos locais estão ausentes, incompletos ou alterados. As mensagens de modelo são em português e não mostram caminhos absolutos. | Implementado e testado para erros de modelo. Outros erros ainda exibem o texto da biblioteca, às vezes em inglês |
| RF-12 | Instalar os modelos locais por download HTTPS ou por cópia de uma pasta local, verificando tamanho e SHA-256 de cada arquivo antes de usá-lo. | Implementado e testado (cópia local validada; download coberto por testes automatizados) |
| RF-13 | Verificar os recursos locais sem abrir a interface (`--check-resources`), com código de saída 0, 1 ou 2. | Implementado e testado, também no executável |

## Requisitos não funcionais

| ID | Requisito | Situação |
| --- | --- | --- |
| RNF-01 | Não abrir o microfone físico; capturar só o loopback da saída escolhida. | Implementado |
| RNF-02 | Não gravar o áudio em arquivo. | Implementado |
| RNF-03 | Executar a inferência localmente, sem enviar áudio ou texto da sessão a terceiros. O aplicativo não contém código de download nem abre conexões; só o instalador de modelos usa a rede. | Implementado e testado |
| RNF-04 | Manter a interface responsiva, separando captura, inferência e interface em threads. | Implementado |
| RNF-05 | Limitar o atraso descartando a janela antiga quando a fila de áudio está cheia. | Implementado. O descarte ainda não é informado ao usuário |
| RNF-06 | Funcionar no Windows com Python 3.13 a partir do código-fonte. | Windows 11: validado. Windows 10: pendente |
| RNF-07 | Instalar por usuário, sem privilégios de administrador. | Pendente: o instalador está configurado, mas não foi gerado nem testado |
| RNF-08 | Funcionar sem fontes instaladas, com a Manrope embutida. | Implementado |
| RNF-09 | Verificar o código com pytest e Ruff (lint e formato) a cada push e pull request. | Implementado |
| RNF-10 | Após a configuração inicial, funcionar integralmente offline: captura, transcrição e tradução sem rede e sem enviar áudio ou texto a serviços externos. | Parcial. Validado com a rede bloqueada pelo código-fonte e pelo executável (verificação, carga dos modelos, tradução, interface e erros). Captura WASAPI e áudio real sem rede: pendentes |
| RNF-11 | Recusar recursos locais ausentes, incompletos ou alterados, sem tentar baixá-los. | Implementado e testado, também no executável |

## Critérios de qualidade

Ainda não defini metas quantitativas de latência, taxa de erro de palavras, uso de memória ou hardware mínimo. A única medição feita até agora é indicativa: com uma amostra de fala sintética, cada janela de 3 s levou cerca de 5 s para ser processada em CPU, o que não atende a tempo real.

## Pendências

- Validar a captura WASAPI e o uso com áudio real na versão atual, inclusive sem rede (RF-02, RNF-10).
- Definir metas de latência e hardware mínimo.
- Validar o Windows 10 (RNF-06) e o instalador (RNF-07).
- Validar reuniões profissionais como cenário de uso.
