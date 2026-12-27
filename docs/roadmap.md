# Roadmap

O VoxNexo é um protótipo funcional. Os itens abaixo são os próximos passos que planejei, em ordem de prioridade. Nenhum deles está concluído, e não há prazos definidos.

## Prioridades

| # | Item | Objetivo |
| --- | --- | --- |
| 1 | Validação ponta a ponta no Windows | Testar a captura WASAPI com conteúdo real na versão atual, inclusive sem rede, e registrar roteiro, duração e resultados |
| 2 | Instalação e distribuição | Gerar e testar o instalador, definir como entregar os modelos junto com o aplicativo e avaliar um build onedir para reduzir o tempo de partida |
| 3 | Licenciamento | Definir a licença do projeto e cumprir as obrigações das licenças embutidas no executável antes de qualquer distribuição pública |
| 4 | Testes automatizados | Cobrir captura, reamostragem, montagem de janelas e ciclo de vida do `LiveTranslator` com dados sintéticos e dispositivos simulados |
| 5 | Medição de desempenho | Medir latência, uso de CPU e memória e taxa de descarte em diferentes computadores antes de publicar números |

## Pendências de compatibilidade

- Validar o Windows 10 ou ajustar os requisitos.
- Validar reuniões profissionais como cenário de uso.

## Melhorias planejadas

- Avisar o usuário quando janelas de áudio forem descartadas.
- Mostrar mensagens em português também para erros de áudio e de dispositivo.
- Fixar as versões das dependências (arquivo de lock) e centralizar a versão do aplicativo em um único arquivo.
- Avaliar assinatura de código para o executável e o instalador.
- Suportar idiomas de origem além do inglês.
- Avaliar a qualidade da tradução em diferentes condições de áudio.
- Oferecer monitoramento local opcional de desempenho, sem coletar áudio nem o conteúdo das transcrições.
- Produzir capturas de tela e uma demonstração do aplicativo.
