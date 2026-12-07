# Seletor em carrossel — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trocar o seletor do Omarchy (dois cliques na área de trabalho) por um carrossel próprio do Atelier dentro do plugin de fundo, e remover o painel da barra.

**Architecture:** O índice (`~/.cache/atelier/index.json`, gerado por `atelier/index.py`) ganha o campo `anim`. O plugin de fundo (`packaging/background-plugin/`) ganha `Selector.qml` (visual do protótipo) e `selector.js` (lógica pura testável), carregados por um `Loader` só quando abertos; escolher roda `atelier-cli apply <id> --monitor <m>`. O caminho antigo (`pick` no `engine_bridge.py` + `picker.py` herdado) e o painel da barra saem; um script em `tools/` remove o painel da configuração com backup e sabe desfazer.

**Tech Stack:** Python 3 (unittest), Quickshell/QML (Qt 6.12, QtMultimedia, QtQuick.Effects), qmltestrunner.

**Spec:** `docs/superpowers/specs/2026-12-07-atelier-seletor-carrossel-design.md` (inclui a seção "Esclarecimentos"). Protótipo visual aprovado: `docs/superpowers/specs/2026-12-07-seletor-prototipo.qml`.

## Global Constraints

- Mensagens ao usuário em pt-BR. Commits com assunto em pt-BR e a linha final `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Nunca `git push`. Nunca `git add -A`; adicione só os arquivos da tarefa.
- Não mexer no desktop real (nada de `omarchy plugin ...`, `omarchy restart`, cópia para `~/.config/omarchy/plugins/`) — só a Tarefa 6 faz isso, e quem a executa é o controlador.
- Valores visuais exatos (do spec): camada Overlay, tela inteira, `ExclusionMode.Ignore`, teclado exclusivo, namespace `atelier-selector`; escurecido preto 35%; cartão altura 430, meio 16:9 (764), estreitos 96, espaço 10, cantos 18, sem borda; estreitos escala 0,94 e véu preto 25%; transições 380 ms `Easing.OutCubic`; selo `IMG`/`CENA`/`VID` monoespaçado 10 px negrito, texto claro sobre preto 80%, cantos 4; nome 20 px claro com contorno escuro; abrir: escurecido 260 ms, fileira desliza 260 px da direita em 420 ms `OutCubic`, opacidade 300 ms; miniaturas assíncronas com `sourceSize.height` 430.
- Notificações via `notify-send` com título `atelier`; erro do índice: `atelier: lista de wallpapers indisponível. rode atelier-cli reindex.` (texto exato do spec; título `atelier`, corpo `lista de wallpapers indisponível. rode atelier-cli reindex.`).
- Comandos externos sempre como lista de argumentos (sem shell).
- Fechado = nada carregado: o carrossel inteiro vive num `Loader` com `active: false` quando fechado.
- Testes: `python -m unittest discover -s tests/core`, `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests/qt`, `QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qmltestrunner -input tests/ui`.

## Review Focus

1. Índice com item cujo `project.json` tem `file` apontando para fora da pasta (`../../etc/x`, absoluto, link simbólico para fora) → `anim` vazio. (Tarefa 1)
2. Monitor sem entrada em `current`, ou `current` com id que não está na lista → abre no primeiro item, sem erro. (Tarefa 2)
3. Roda do mouse de touchpad (deltas pequenos, de 15 em 15) → só anda um passo a cada 120 acumulados, nos dois sentidos. (Tarefa 2)
4. Lista vazia (índice válido com `items: []`) → o carrossel não abre e notifica o mesmo erro do índice. (Tarefas 2 e 3)
5. Pedido de abrir com o carrossel já aberto em outro monitor → fecha o primeiro e abre no novo; nunca duas janelas. (Tarefa 3)

---

### Task 1: campo `anim` no índice

**Files:**
- Modify: `atelier/index.py` (`build_index`, nova função `anim_for`)
- Test: `tests/core/test_index.py`

**Interfaces:**
- Produces: `anim_for(item: dict) -> str` em `atelier/index.py`; cada item do índice passa a ter `'anim': str` (caminho absoluto ou `''`). `item` é o dicionário de `Library.wallpapers()` (campos `kind` em {'Estático','Cena','Vídeo'} e, para Workshop, `project` = pasta do projeto).

- [ ] **Step 1: Testes que falham** em `tests/core/test_index.py`, classe `Anim`, usando pastas temporárias:
  - `test_video_uses_project_file`: projeto com `project.json` `{"file":"v.mp4"}` e `v.mp4` presente, `kind='Vídeo'` → `anim_for` devolve o caminho absoluto resolvido de `v.mp4`.
  - `test_video_without_file`: `file` ausente, ou arquivo inexistente → `''`.
  - `test_video_file_outside_project`: `file` = `'../fora.mp4'` (existente fora), `file` absoluto, e `file` sendo link simbólico para fora → `''` nos três.
  - `test_scene_with_gif`: `kind='Cena'` com `preview.gif` (arquivo comum) → caminho dele; sem gif → `''`; `preview.gif` sendo diretório → `''`.
  - `test_image_and_bad_json`: `kind='Estático'` → `''`; `kind='Vídeo'` com `project.json` inválido → `''`.
  - `test_index_items_have_anim`: `build_index` (com os mesmos fakes que os testes existentes de `build_index` usam) produz `'anim'` em todos os itens.
- [ ] **Step 2:** `python -m unittest tests.core.test_index -v` → falha (`anim_for` não existe).
- [ ] **Step 3:** Implementar `anim_for`; regra de contenção: `Path(...).resolve()` tem de ser relativo à pasta do projeto resolvida (`is_relative_to`) e `is_file()`. Nunca levanta exceção (OSError/ValueError/JSON → `''`). Adicionar `'anim': anim_for(w)` aos itens em `build_index`. Atualizar a docstring do módulo: o índice é lido pelo seletor do plugin de fundo (não mais pelo painel).
- [ ] **Step 4:** a suíte core inteira passa.
- [ ] **Step 5:** commit `feat(índice): campo anim para o seletor`.

### Task 2: lógica do seletor (`selector.js`)

**Files:**
- Create: `packaging/background-plugin/selector.js` (`.pragma library`)
- Test: `tests/ui/tst_selector.qml`

**Interfaces:**
- Produces (todas puras):
  - `parseIndex(text: string) -> {items: Array, current: Object} | null` — `null` se JSON inválido, sem `items` array, ou lista vazia.
  - `startIndex(items: Array, current: Object, monitor: string) -> int` — índice do item cujo `id === current[monitor]`; 0 se não achar.
  - `badge(kind: string) -> string` — `'Cena'→'CENA'`, `'Vídeo'→'VID'`, qualquer outro → `'IMG'`.
  - `wheel(acc: number, delta: number) -> {steps: int, acc: number}` — acumula; cada 120 acumulados negativos = +1 passo (para a direita), positivos = −1; devolve o resto.
  - `applyCommand(cli: string, id: string, monitor: string) -> Array<string>` — `[cli, 'apply', id, '--monitor', monitor]`.
  - `shouldApply(item: Object, current: Object, monitor: string) -> bool` — `false` se `item.id === current[monitor]`.
  - `isVideo(path: string) -> bool` — `true` se não termina em `.gif` (case-insensitive) e não é vazio.

- [ ] **Step 1: Testes que falham** (`TestCase` name `SelectorLogic`, importando `"../../packaging/background-plugin/selector.js" as Sel`):
  - `parseIndex('x')`, `parseIndex('{}')`, `parseIndex('{"items":[]}')` → `null`; `parseIndex('{"items":[{"id":"a"}],"current":{"DP-1":"a"}}').items.length === 1`; sem `current` → `current` é `{}`.
  - `startIndex([{id:'a'},{id:'b'}], {'DP-1':'b'}, 'DP-1') === 1`; monitor ausente → 0; id inexistente → 0.
  - `badge('Cena')==='CENA'`, `badge('Vídeo')==='VID'`, `badge('Estático')==='IMG'`, `badge(undefined)==='IMG'`.
  - `wheel(0,-120)` → `{steps:1, acc:0}`; `wheel(0,120)` → `{steps:-1, acc:0}`; oito chamadas encadeadas com `-15` → só a última dá `steps:1`; `wheel(0,-250)` → `{steps:2, acc:-10}`.
  - `applyCommand('/x/atelier-cli','workshop:1','DP-1')` igual à lista acima.
  - `shouldApply({id:'a'},{'DP-1':'a'},'DP-1') === false`; outro monitor → `true`.
  - `isVideo('/a/b.GIF')===false`, `isVideo('/a/v.mp4')===true`, `isVideo('')===false`.
- [ ] **Step 2:** `QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qmltestrunner -input tests/ui/tst_selector.qml` → falha.
- [ ] **Step 3:** Implementar `selector.js`.
- [ ] **Step 4:** a suíte QML inteira passa.
- [ ] **Step 5:** commit `feat(fundo): lógica do seletor em carrossel`.

### Task 3: `Selector.qml` e ligação no plugin de fundo

**Files:**
- Create: `packaging/background-plugin/Selector.qml`
- Modify: `packaging/background-plugin/Background.qml` (`openSelector`, `openSelectorForFocused`, remover `bgSwitchProc` da escolha, `Loader`, `Process` de aplicar/reindexar)
- Test: `tests/ui/tst_selector_view.qml` (carrega `Selector.qml` como componente, sem janela de layer-shell — ver Step 1)

**Interfaces:**
- Consumes: `selector.js` (Tarefa 2); índice com `id, name, kind, thumb, anim` (Tarefa 1); `atelier-cli` em `<raiz do repo>/atelier-cli` (mesmo padrão de caminho fixo do `engineHelper`).
- Produces:
  - `Selector.qml`: um `Item` (o conteúdo visual) com propriedades `items: var`, `currentIndex: int`, sinais `chosen(var item)` e `dismissed()`; teclas ←/→/Enter/Esc e roda tratadas dentro dele. A janela de layer-shell (`PanelWindow`, Overlay, namespace `atelier-selector`) fica em `Background.qml`, dentro de um `Loader` com `active: root.selectorScreen !== ""` e `screen` = tela de nome `selectorScreen`.
  - `Background.qml`: `openSelector(screenName)` lê o índice (FileView ou leitura síncrona), usa `Sel.parseIndex`; se `null` → notifica o erro do índice e roda `atelier-cli reindex` destacado; senão define `selectorItems`, `selectorStart = Sel.startIndex(...)` e `selectorScreen`. Abrir com outro já aberto troca a tela (o Loader recria). `closeSelector()` zera `selectorScreen`. Em `chosen(item)`: fecha; se `Sel.shouldApply` → `Process` com `Sel.applyCommand(...)`; se sair com código ≠ 0, notifica a primeira linha do stderr (até 200 caracteres), título `atelier`.
  - IPC `pick(screenName)` e `pickFocused()` continuam, agora abrindo o carrossel. `applyPickerSelection` e `atelierApply` continuam intactos.

- [ ] **Step 1: Teste que falha** `tests/ui/tst_selector_view.qml` (`TestCase` name `SelectorView`, `when: windowShown`), instanciando `Selector.qml` com 3 itens fictícios (thumbs inexistentes) e `currentIndex: 1`:
  - `keyClick(Qt.Key_Right)` → `currentIndex === 2`; `Qt.Key_Left` duas vezes → 0; não passa de 0 nem do último.
  - `Qt.Key_Return` emite `chosen` com o item do índice atual (`SignalSpy`); `Qt.Key_Escape` emite `dismissed`.
  - O texto do nome mostra `items[currentIndex].name`; o selo do item 0 com `kind:'Vídeo'` mostra `VID`.
  - Com `anim` de vídeo no item do meio, existe exatamente um `Video`/player ativo; ao mudar para um item sem `anim`, nenhum (verifique por `objectName` — use `objectName: "selectorVideo"` no `Loader` do vídeo e `"selectorGif"` no `AnimatedImage`, checando `item !== null`/`visible`).
- [ ] **Step 2:** rodar só esse teste → falha.
- [ ] **Step 3:** Implementar `Selector.qml` portando o protótipo (`docs/superpowers/specs/2026-12-07-seletor-prototipo.qml`) com os valores da seção Global Constraints e sem bordas; lógica via `selector.js`. Ligar em `Background.qml` como descrito em Interfaces. O duplo clique existente continua chamando `root.openSelector(panel.modelData.name)`.
- [ ] **Step 4:** suíte QML e core passam. Smoke: `QT_QPA_PLATFORM=offscreen timeout 5 qs -p packaging/background-plugin/Background.qml` não é exigido (precisa do ambiente da shell); em vez disso, `qmllint` não é obrigatório — registre no relatório o que foi possível validar.
- [ ] **Step 5:** commit `feat(fundo): seletor em carrossel no lugar do seletor do Omarchy`.

### Task 4: remover o caminho antigo de escolha

**Files:**
- Modify: `packaging/engine_bridge.py`
- Delete: `tests/core/test_quick_picker.py`
- Modify: `tests/core/test_engine_bridge.py`

**Interfaces:**
- Produces: `engine_bridge.py` aceita só `render <project> <monitor>` e `palette <path>`; qualquer outra ação (inclusive `pick`) → `AtelierError('Operação de integração inválida.')`, saída 1. Não carrega mais `picker.py` nem põe `p.helper` no `sys.path`; `module.STEAM=` some.

- [ ] **Step 1:** Em `tests/core/test_engine_bridge.py`, teste que falha: `pick` agora é inválido (subprocesso sai 1 com `Operação de integração inválida.` no stderr); e, com `Paths` apontando para um `helper` sem `picker.py`, `render` com projeto desconhecido ainda chega ao erro `Projeto fora das bibliotecas Steam reconhecidas.` (prova que não depende do módulo antigo).
- [ ] **Step 2:** rodar → falha.
- [ ] **Step 3:** Remover a carga do módulo, a ação `pick`, o `module.STEAM=` e o `sys.path` do helper; apagar `tests/core/test_quick_picker.py`; ajustar a docstring do arquivo.
- [ ] **Step 4:** suíte core passa.
- [ ] **Step 5:** commit `refactor(fundo): remove o seletor herdado do engine_bridge`.

### Task 5: remover o painel da barra (código + script)

**Files:**
- Create: `tools/panel_remove.py`
- Test: `tests/core/test_panel_remove.py`
- Delete: `packaging/panel-plugin/` (pasta inteira), `tests/ui/tst_panel.qml`
- Modify: `atelier/cli.py` (docstring/ajuda: "índice do seletor", não "do painel"), `atelier/supervisor.py:281` (comentário), `README.md`, `docs/VALIDATION.md` (seção nova "Seletor em carrossel — 2026-12-07"; marcar o painel como removido)

**Interfaces:**
- Produces: `tools/panel_remove.py` com `remove(paths, runner=run) -> dict` e `restore(paths, backup: str, runner=run) -> dict`, `main(argv)` com `remove` | `restore <dir-de-backup>`; mesmo estilo de `tools/background_switch.py` (reusar `Paths`, `atomic_json`, `run`, `AtelierError`). `PANEL_ID = 'io.github.znyderw.atelier'`.
  - `remove`: cria `~/.local/share/atelier/backups/panel-remove-<AAAAmmddTHHMMSS>/` com cópia do `shell.json`; roda `['omarchy','plugin','disable',PANEL_ID]`; relê o `shell.json` e, se a ordem dos outros widgets mudou ou o widget ainda está lá, regrava o layout = layout do backup sem as entradas `{'id': PANEL_ID}` (todas as seções); move a pasta `~/.config/omarchy/plugins/<PANEL_ID>` (se existir, recusa se for link simbólico) para dentro do backup; apaga `~/.cache/atelier/panel-index.json` se existir. Devolve `{'backup': <dir>}`. Idempotente: se o plugin não está no layout nem instalado, devolve `{'backup': None, 'already': True}` sem rodar nada.
  - `restore`: devolve a pasta do plugin, restaura o `shell.json` do backup e roda `['omarchy','plugin','enable',PANEL_ID]`.
  - O layout fica onde o `background_switch.py` já procura (`_layout`); siga a mesma leitura.

- [ ] **Step 1: Testes que falham** em `tests/core/test_panel_remove.py`, com `Paths` temporário e `runner` falso que grava chamadas (padrão de `test_background_switch.py`):
  - remove tira só o painel, preserva a ordem dos demais e o backup contém o `shell.json` original;
  - se o `disable` falso embaralhar a ordem, o layout final é o do backup sem o painel;
  - a pasta do plugin vai para o backup; link simbólico → `AtelierError` e nada muda;
  - segunda chamada → `already: True`, nenhum comando rodado;
  - restore devolve tudo e chama `enable`.
- [ ] **Step 2:** rodar → falha.
- [ ] **Step 3:** Implementar o script; apagar o código do painel e o teste QML dele; atualizar textos (README: tirar "Painel na barra", descrever o seletor em carrossel aberto com dois cliques; remover "Um seletor de wallpaper em carrossel" dos próximos passos).
- [ ] **Step 4:** as três suítes passam; `grep -rn "panel-plugin" --include=*.py --include=*.qml --include=*.md . | grep -v docs/superpowers` não acha nada.
- [ ] **Step 5:** commit `feat: remove o painel da barra`.

### Task 6: instalar e conferir no desktop (controlador)

- [ ] Rodar as três suítes.
- [ ] `python3 tools/background_switch.py install` e reiniciar a shell (`omarchy restart shell`), conferindo que o plugin de fundo responde (`omarchy-shell background atelierCapabilities` com `engine: supervisor`).
- [ ] `python3 atelier-cli reindex` e conferir `anim` em vídeos e cenas com gif.
- [ ] `python3 tools/panel_remove.py remove`; conferir a barra sem o ícone e com a ordem preservada.
- [ ] `omarchy-shell background pick <monitor>` nos dois monitores: capturar com `grim`, conferir visual; Esc fecha; depois de fechar, nenhum processo/janela do seletor (`hyprctl layers` sem `atelier-selector`).
- [ ] Com o seletor aberto sobre uma cena, confirmar que o supervisor mantém a cena `live` (`omarchy-shell background engineStatus`). Se pausar, ajustar a política para ignorar o namespace `atelier-selector` (no escopo, spec item 1).
- [ ] Aplicar pelo seletor uma imagem (atalho de teclado simulado via IPC não existe: usar `atelier-cli apply` só para validar o comando montado) e registrar em `docs/VALIDATION.md`.
- [ ] Commit `docs: validação do seletor em carrossel`.
