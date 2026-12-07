# Validação — candidata 0.3.0

## Resultados executados em 30/10/2026

| Verificação | Resultado |
|---|---|
| Serviços Python | 44 testes passaram |
| QML/Qt Quick Test | 3 cenários passaram; 9 entradas incluindo init/cleanup |
| Runtime Python/PySide6 | 1 teste real passou; sem skip |
| Descoberta na instalação real | 252 wallpapers, 143 Workshop, 24 temas |
| Extração real, sem aplicar | 28 cores geradas com o gerador anterior |
| Cache real em diretório temporário | PNG de 200702 bytes gerado |
| Sintaxe Python e shell | Verificadas |
| Instalação e rollback | Testados em home temporária, sem integração real |
| Desktop e monitores físicos | Não testados; socket Hyprland inacessível nesta sessão |

Os casos cobrem múltiplas bibliotecas Steam simuladas, metadados incompatíveis,
travessia de caminhos, arquivos corrompidos e versões futuras de preferências,
escritas concorrentes, migração sem perda, reinício dos serviços, monitor ausente,
falhas/timeouts, aplicação simulada via IPC, proteção de default, preservação de
campos TOML, overlays, importação e lixeira, thumbnails e reversão protegida.

Os cenários QML cobrem o painel com cliques e redimensionamento, a comunicação da
apresentação com um backend simulado e os métodos da ponte com uma shell simulada.
Esses testes não reproduzem Quickshell/Wayland nem verificam renderização animada.

## Versões identificadas

- Omarchy 4.0.6-1.
- Hyprland 0.56.2-4.
- Quickshell 0.3.2.r7.g2b4501a-1.
- linux-wallpaperengine-git r643.a0ddce58-1.
- Python 3.14; PySide6 6.12.0; ferramentas Qt Quick Test 6.12.0.

O `--help` do renderizador instalado confirma os argumentos usados pelo adaptador.
Isso não prova que todos os projetos do Workshop sejam suportados pelo motor.
O diagnóstico completo local está em [real-check.json](real-check.json).

## Repetir os testes

A partir da raiz do projeto:

```bash
python -m unittest discover -s tests/core -v
QT_QPA_PLATFORM=offscreen QT_QPA_PLATFORMTHEME= QT_QUICK_BACKEND=software \
  /usr/lib/qt6/bin/qmltestrunner -input tests/ui -o -,txt
python -m unittest discover -s tests/qt -v
python tools/diagnose.py
```

O último conjunto deve executar efetivamente, sem skip, antes da aprovação gráfica.
O teste do runtime inclui os serviços reais em home temporária, criação da janela
e o provedor de miniaturas; ele não aplica temas nem inicia renderizadores.
A implementação do provedor segue o contrato de
[QQuickImageProvider](https://doc.qt.io/qtforpython-6/PySide6/QtQuick/QQuickImageProvider.html).

## Roteiro obrigatório na sessão gráfica

Esta etapa requer aprovação antes de ativar o candidato do plugin.

1. Instalar/disponibilizar PySide6 e passar `tests/qt` sem skip.
2. Abrir `./run-atelier`: conferir biblioteca real, thumbnails, filtros, favoritos,
   importação, editor e diagnóstico. Fechar/reabrir e confirmar persistência.
3. Verificar novamente os hashes da integração e preparar/revisar o patch.
4. Após autorização, ativar a integração candidata com backup validado.
5. Aplicar uma imagem estática em cada monitor. Conferir que só o monitor escolhido
   mudou e que a seleção é persistida.
6. Aplicar uma cena e um vídeo em monitores diferentes; confirmar o limite de um
   processo do motor por monitor. Repetir a mesma escolha e trocar rapidamente.
7. Testar as políticas default, automática, manter cores e paleta de outro tema;
   conferir as exceções e restaurar default sem alterar seu arquivo.
8. Testar seleção de monitor, desconexão/reconexão e indisponibilidade da shell.
9. Conferir duplo clique esquerdo, ausência de clique direito no desktop, abertura
   pelo launcher e foco da instância existente.
10. Fechar/reabrir o app, reiniciar a shell com autorização e depois encerrar/entrar
    na sessão para confirmar a recuperação dos renderizadores e preferências.
11. Exercitar rollback e confirmar retorno da integração anterior.
12. Somente então aprovar o Atelier como gerenciador definitivo.

## Limitações conhecidas

- O runtime PySide6 passou em modo offscreen. A validação na sessão gráfica e
  a confirmação real da ponte estão pendentes da primeira abertura pelo launcher.
- Detecção de hotplug é feita ao atualizar e novamente antes de aplicar; não há
  polling contínuo. Um monitor salvo que desapareceu exige nova seleção.
- Temas sem colors.toml não entram no editor; nenhum arquivo antigo é convertido
  automaticamente. Os 24 temas reconhecidos nesta instalação têm colors.toml.
- Cenas web/aplicações do Workshop não são reproduzidas; somente scene/video.
- Uma troca de cores cria um tema transportador próprio, preservando os fundos.
  Esses transportadores ficam ocultos da galeria e são mantidos para recuperação;
  ainda não há coleta automática deles ou dos backups.
- A lixeira de temas e imagens é recuperável pelos arquivos locais; não há uma
  página visual de lixeira. A recuperação está documentada.
- Salvar rascunhos preserva os valores TOML desconhecidos, mas reserializa o arquivo;
  comentários e formatação originais permanecem apenas no tema de origem.
- Os avisos remanescentes do qmllint são de escopo/contexto dinâmico, não erros de
  sintaxe; a ponte Python precisa da validação de execução prevista acima.

## Preservação ao encerrar a preparação

Foram comparados 77 arquivos relevantes com o backup anterior. O tema default,
os scripts antigos e o plugin instalado conferem. Dois arquivos mudaram durante
a execução, sem gravações por este trabalho: `shell.json` passou a indicar a barra
transparente, e `background-monitors.json` registra outras escolhas de wallpapers.
Essas alterações do ambiente foram preservadas. A migração fará outro backup do
estado vigente, sem restaurar o estado antigo sobre esses ajustes.

A pasta de dados real `~/.local/share/atelier` ainda não havia sido criada nesta
validação: os testes de gravação foram realizados em diretórios temporários.

## Atualização da instalação

O launcher foi instalado em 30/10/2026, com backup em
`/home/znyder/configs/backups/atelier-functional-20261030T035916Z/`.
A primeira abertura executa `tools/activate.py`, que testa o runtime, instala a
ponte e verifica sua resposta, com reversão protegida em caso de falha.
Foram acrescentados 4 testes do ativador (já ativo, sucesso, ausência de confirmação
e mudança externa no plugin). Todos passaram em ambiente temporário.

A renderização real offscreen mostrou os 252 wallpapers e 24 temas, com imagens
carregadas pelo provedor assíncrono. Captura em `docs/real-library.png`.
O acesso gráfico direto foi negado pelo sandbox (EPERM), e a solicitação de
execução fora dele foi rejeitada automaticamente. Não foi utilizado outro canal
para contornar essa restrição. A ponte instalada continua sendo a versão anterior
até a primeira abertura autorizada pelo usuário no launcher.

## Correção da espera de inicialização — 30/10/2026

Uma tentativa de ativação falhou antes de instalar a ponte: o teste usava um
loop Python com QTest.qWait, que podia atrasar a thread do backend e exceder os
cinco segundos. A espera passou a usar QEventLoop com sinal de conclusão e prazo
máximo de 20 segundos. A verificação de busy e os testes de conteúdo permanecem;
nenhum teste foi removido ou ignorado. A limpeza da janela e do executor ocorre
em finally, inclusive em falhas.

O teste passou por unittest e pela invocação -c usada pelo instalador. O diálogo
de falha agora escapa o texto para impedir que nomes como <module> sejam tratados
como marcação GTK; um teste de regressão cobre a mensagem e o log original.
O plano de migração foi regenerado e agora inclui o hash dos testes Qt.

## Ponte ausente após hot reload — 30/10/2026

Os logs da shell registraram recargas do plugin às 01:05, mas a consulta da
ponte não confirmou a versão instalada. O rollback restaurou o arquivo anterior
e removeu o launcher, conforme seu comportamento antigo. Não houve confirmação
da nova ponte no desktop nesta sessão do agente.

A ativação agora tenta hot reload e depois uma reinicialização pelo comando
oficial `omarchy restart shell`. Esse comando aguarda o encerramento das instâncias
anteriores e respeita o bloqueio da sessão. Se a confirmação continuar falhando,
a reversão preserva o launcher e tenta restaurar a shell com o plugin anterior.
A resposta concreta do IPC é incluída no erro; JSON encapsulado em string também
é aceito. O launcher removido pelo rollback anterior foi reinstalado.

49 testes Python passaram, incluindo shell antiga em memória, falha persistente,
recusa de reinicialização e detalhes de erro IPC. O teste real PySide6 também
passou. Os novos casos de reinicialização usam comandos simulados; a confirmação
real será feita na próxima execução na sessão gráfica do usuário.

## Rolagem da biblioteca — 30/10/2026

Corrigida a altura explícita do conteúdo nas galerias de wallpapers e temas.
O ScrollView tinha dois filhos visuais (grade e mensagem vazia), impedindo a
inferência automática da altura total. O teste de regressão reproduziu a falha
antes da alteração e passou depois. Cobertura: roda do mouse sobre miniaturas,
painel contextual aberto/fechado, acesso a Carregar mais e rolagem de temas.
A alteração é apenas QML; a ponte instalada não foi substituída ou reiniciada.
Fechar e reabrir o Atelier carrega a correção.

## Seletor rápido restaurado — 30/10/2026

A pedido do usuário, o duplo clique no desktop volta ao seletor nativo anterior,
sem abrir o Atelier. O helper reutiliza picker.py para a seleção e encaminha seu
JSON ao plugin existente. Renderização, monitor e políticas permanecem na ponte
atual; clique direito continua desativado. O gerador de futuras instalações
preserva o seletor nativo.

Três testes passaram: encaminhamento do resultado, cancelamento sem iniciar
renderizador e contrato do clique no candidato QML. A sintaxe QML foi validada.
O arquivo instalado recebeu backup em `backups/quick-picker-20261030T041630Z`.
O registro do rollback da migração ativa foi atualizado após conferir o hash
anterior. Nenhum tema ou preferência de wallpaper foi alterado.
A recarga visual na sessão do usuário ainda precisa ocorrer; se o componente
estiver em cache, `omarchy restart shell` carrega a nova versão.

## Motor de fundo próprio — 2026-12-05

Troca real no desktop do Pedro (Hyprland, DP-1 e HDMI-A-1, GTX 1650), branch
`motor-de-fundo`. Plugin `io.github.znyderw.atelier-background` ativo; o
`per-monitor-background` ficou desativado (e o `omarchy.background` também).

### Troca
- `python3 tools/background_switch.py install` e `enable`. A primeira tentativa de
  `enable`, logo após o `install`, fez rollback automático: o registro de plugins
  da shell ainda não conhecia o plugin novo (`PluginRegistry.setEnabled: unknown
  plugin ...atelier-background`). Segunda tentativa, sem mudança de código,
  funcionou. **Achado:** `enable` deveria esperar o registro enxergar o plugin
  (corrida entre o inotify do registro e o `enable`).
- `status` depois: `active` = atelier-background, `capabilities.engine = "supervisor"`.
- Escolhas por monitor (`background-monitors.json`) idênticas às de antes
  (`diff` vazio); `bar.layout` idêntico (`diff` do JSON ordenado vazio).
- `pgrep -af 'engine_bridge.py render'` vazio; um único `scene_supervisor.py`.
- Sem erro de QML do plugin no `journalctl` (só avisos antigos de handlers
  duplicados e de `Panel.qml` durante o recarregamento).

### Critérios medidos
| Critério | Comando | Resultado |
|---|---|---|
| Cena coberta desliga | janela `kitty --class atelier-t8-test` aberta em DP-1; `pgrep -f '^./linux-wallpaperengine --'` | renderer sumiu em 5,7 s (N = 5 s + 0,3 s + ~0,4 s); passou |
| Volta ao descobrir | `hyprctl dispatch 'hl.dsp.window.close({ window = "pid:<pid>" })'` | renderer de volta em 0,37 s; passou |
| VRAM | `nvidia-smi --query-gpu=memory.used` | 1444 MiB com a cena, 831 MiB coberta (~610 MiB liberados). `--query-compute-apps` nunca lista o renderer (é app gráfico), então usei o total |
| CPU parado | `/proc/<supervisor>/stat` (utime+stime) em 60 s, renderer ativo, `pidstat` ausente | 0 ticks, 0,000 % (meta < 0,5 %); passou |
| Áudio | `pactl list sink-inputs` | só Spotify, nenhum linux-wallpaperengine; passou |
| GameMode | `omarchy-shell background suspendEngine` / `resumeEngine` | 1 renderer e 1432 MiB, depois 0 e 793 MiB, depois 1 e 1430 MiB; passou |
| `omarchy restart shell` | contagem de renderers, supervisores e bridges antes/depois | 1 renderer antes e depois, 1 supervisor, 0 bridges antigos, mesmas escolhas, mesma barra; passou |

Com DP-1 sob o `kitty` do Pedro (workspace 4, janela cobrindo a tela), o renderer
já estava desligado desde o `enable`, como esperado. Para medir, DP-1 foi movido
temporariamente para o workspace 1 (vazio) e depois devolvido ao 4. Nesta versão
do Hyprland o `hyprctl dispatch` usa Lua (`hl.dsp.*`), não a sintaxe antiga.

### A confirmar pelo Pedro
- Tela cheia no monitor 1: a cena do monitor 2 continua animando (visual).
- `omarchy-theme-bg-set` / troca de tema: troca o fundo e encerra as cenas
  (não executado: altera o tema do usuário).
- App Atelier e seletor em carrossel aplicam um wallpaper em cada monitor.
- Monitor desconectado e reconectado (cena para na hora e volta).
- Baseline do diagnóstico: depois dessas conferências, `python tools/diagnose.py --baseline`
  (não rodei: a validação completa ainda não terminou).

## Etapa 3 — 2026-12-05

Branch `etapa-3`, medido no desktop do Pedro (i3-9100F, GTX 1650 4 GB, driver 615.78).

- Suítes: core 218 OK, QML 59 passed, Qt 4 OK.
- Painel (removido em 2026-12-07, substituído pelo seletor em carrossel) instalado em `~/.config/omarchy/plugins/io.github.znyderw.atelier/` (backup da versão anterior em a pasta de backups do Atelier de 2026-12-05 15:30); `omarchy restart shell`; supervisor novo ativo (`engine: supervisor`).
- `atelier-cli reindex` com cache de miniaturas frio: 198 itens em 20,9 s (smartcrop em paralelo). Com cache pronto, `atelier-cli apply` leva ~19,5 s no total, quase todo na espera da paleta da shell.
- Peso da cena 1504316159 (Black And White Landscape With Fog): `weights.json` = 638 MiB, 1,2% de CPU, 6 amostras. `nvidia-smi -q -d PIDS` no mesmo PID: 638 MiB (diferença 0%). CPU conferida por `/proc/<pid>/stat` em 10 s: 1,2%. Nível: médio.
- Depois da janela de 30 s: 0 processos `nvidia-smi` filhos do supervisor em 60 s (amostrado a cada 0,1 s) e 0 ticks de CPU do supervisor em 60 s.
- Cena coberta: renderer encerrado após o HOLD (0 renderers 8 s depois de voltar ao workspace com janela).
- Recentes: aplicar pelo `atelier-cli` grava `recent.json` e o item vai para o topo do índice (`recent: 0`, com o selo de peso).
- Busca: "medieval" encontra os itens com a tag `Medieval`.
- Pendente com o Pedro (visual): painel (abas, `Tab`, busca, `r`, selo), app (selo nos cards, linha de peso, "esconder pesados") e o tempo de abertura do painel.

## Explorar: workshop e temas — 2026-12-07

Suítes: core 248 OK, Qt 8 OK, QML 76 passed.

Workshop (API real, chave do Pedro, sem imprimir a chave):
- populares / recentes / votados: 24 itens cada, próxima página presente, ~1 s por busca.
- busca "forest": 24 itens (11.105 no total); filtro cenas só `cena`, vídeos só `vídeo`; página 2 carrega pelo cursor.
- prévias em `https://images.steamusercontent.com/ugc/…`; `atelier.log` não contém a chave.

Temas (omarchy.org):
- lista com 473 temas; `batroun` aparece como instalado.
- instalar `851`: 0,7 s, `theme.name` não mudou, aparece na aba de temas como "Personalizado", nenhuma `.atelier-install-*` sobrou; remover mandou para `~/.local/share/atelier/trash/theme-*`.

Cópias de tema:
- dry-run antes: 337 pastas `atelier-applied-*`, 334 a apagar, 3 ficam (incluindo a ativa), nenhuma sem `.atelier-owned.json` na lista.
- reaplicado o tema de origem ativo (mesma aparência): 1,1 s; ficaram 3 cópias, `theme.name` entre elas; galeria com arquivos de 2 links.
- `~/.config/omarchy/themes`: 4,8 GB → 163 MB.

Pendente de conferência do Pedro na tela: abas do Explorar (workshop/temas), `/` e Esc em cada aba e ao voltar para o wallhaven, instalar pelo Steam e ver "instalado" sem reabrir, "remover…" (cancelar inscrição) e o item sumir.

## Seletor em carrossel — 2026-12-07

O painel da barra (`io.github.znyderw.atelier`) foi removido do código; `tools/panel_remove.py remove` tira o plugin do desktop (com backup e `restore`).

A preencher na Tarefa 6:
- [ ] Suítes: core, Qt e QML.
- [ ] Dois cliques no desktop abrem o carrossel; Esc fecha.
- [ ] Setas e roda rolam; Enter e clique aplicam.
- [ ] Card central anima para vídeo e cena com prévia animada.
- [ ] Painel removido: layout da barra igual ao anterior, sem o ícone.

### Resultado no desktop — 2026-12-07 17:56
- `background_switch.py install` + `enable`: plugin do Atelier ativo, `engine: supervisor` (o desktop estava no plugin antigo antes).
- `atelier-cli reindex`: 221 itens, 26 com `anim`.
- `panel_remove.py remove`: painel fora da barra, ordem preservada (backup em ~/.local/share/atelier/backups/panel-remove-20261207T175602).
- `omarchy restart shell`: volta com o plugin do Atelier.
- `omarchy-shell background pick DP-1`: carrossel abre no wallpaper atual, visual igual ao protótipo; camada `atelier-selector`; cena continua `active`; Esc fecha e a camada some.
- Não conferido: aplicar pelo carrossel, monitor HDMI-A-1, animação de vídeo no cartão do meio.
