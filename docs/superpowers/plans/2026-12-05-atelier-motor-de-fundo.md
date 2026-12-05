# Motor de fundo próprio do Atelier: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trocar o plugin de terceiros per-monitor-background por um plugin do Atelier e por um supervisor de cenas. O supervisor encerra o linux-wallpaperengine quando o monitor está coberto (aparece uma foto da cena) e o religa quando o fundo fica visível.

**Architecture:** O plugin `io.github.znyderw.atelier-background` é um clone do fundo oficial (`clonedFrom: omarchy.background`). Ele parte do `Background.qml` já editado do per-monitor-background e mantém a IPC `background` e a ponte Atelier v1. Em vez de um processo por monitor, o plugin roda **um** supervisor em Python, `packaging/scene_supervisor.py`, e os dois conversam por linhas JSON no stdin/stdout. O supervisor reage ao socket de eventos do Hyprland e só consulta o `hyprctl` depois de um lote de eventos. Com o desktop parado, ele dorme no `select` sem timeout.

**Tech Stack:** Python 3.14 (só a biblioteca padrão no supervisor), Quickshell/QML (`Quickshell.Io.Process` com `stdinEnabled`), `unittest`, `qmltestrunner`.

**Spec:** `docs/superpowers/specs/2026-12-04-atelier-background-panel-design.md` (seções 1 e 2, ordem de entrega 1 e 2, critérios de aceite).

## Escopo deste plano e o que mudou desde o design

- **Fica para outros planos:** etapa 3 (índice, categorias, smartcrop, `atelier-cli`, **medição e selo de peso**), etapa 4 (painel definitivo) e etapa 5 (Explorar). O painel de teste `io.github.znyderw.atelier` continua como está.
- **Já respondido no código do Omarchy 4.5.0-3** (spike reduzido):
  - `["service","bar-widget"]` é aceito (`shell.qml:1414` entrega `service` ao painel). Mesmo assim, o fundo vira um plugin **separado** do painel, porque ligar e desligar o plugin do painel reordenou a barra (sessão de 04/12).
  - Dois clones de `omarchy.background` **não rodam juntos**: `resolveEnabledId` (`services/PluginRegistry.qml:170`) escolhe um só, e a IPC `background` teria dois donos. Por isso a troca é atômica e tem rollback automático (Task 7). O "rodar em paralelo até a troca" do design fica impossível.
  - O OWE envia `{"cmd":"skip","outputs":[...]}` ao renderer (`strings /usr/bin/owed`), mas `owe set` troca o symlink do fundo compartilhado, o que apaga as escolhas por monitor (`clearStaleMonitorBackgrounds`). **Decisão deste plano:** os vídeos do Workshop continuam no linux-wallpaperengine e passam pelo supervisor, com a mesma regra das cenas. A D-008 (vídeos pelo OWE) é adiada e precisa de confirmação do Pedro.
- **T-008 resolvida:** o `playback_policy.py` foi commitado em `5d4e5a9`.

## Global Constraints

- Comando do renderer, exato: `linux-wallpaperengine --silent --no-fullscreen-pause --fps 30 --disable-mouse --layer background --assets-dir <assets> --scaling fill --screen-root <monitor> --bg <projeto>` (D-003, D-004).
- Nenhum áudio: `--silent` sempre.
- N (tempo coberto antes de desligar) = **5,0 s**; atraso dos eventos = **0,3 s**. Os dois são constantes nomeadas em `atelier/scene_rules.py`.
- Foto da cena: `~/.cache/atelier/scene-stills/<id do Workshop>.png`. Sem ela, usa o `preview` do `project.json`.
- Sem laço de consulta: o supervisor só acorda por stdin, socket do Hyprland, término de processo (pidfd) ou um prazo agendado.
- Monitor válido: `^[A-Za-z0-9_.:-]+$`. Projeto válido: só os de `atelier.core.workshop_items()`.
- Supervisor: só biblioteca padrão. Nada de Qt e nada de dependência nova.
- Manter `PR_SET_PDEATHSIG`, a remoção de órfãos (`reap_stale`) e o lock por monitor (`~/.local/state/atelier/renderers/<monitor>.lock`).
- A IPC `background` mantém os nomes de hoje: `set`, `setInstant`, `transition`, `themeTransition`, `refresh`, `pick`, `pickFocused`, `atelierCapabilities`, `atelierApply`, `suspendEngine`, `resumeEngine`, `engineStatus`.
- Texto vindo de arquivos no QML: `textFormat: Text.PlainText`.
- Mensagens para o usuário em português do Brasil.
- Testes: `python -m unittest discover -s tests/core -v`, `/usr/lib/qt6/bin/qmltestrunner -input tests/ui -o -,txt` e `python -m unittest discover -s tests/qt -v` continuam passando.

## Review Focus

1. **`omarchy restart shell` ou queda da shell com cenas rodando:** nenhum `linux-wallpaperengine` órfão fica na GPU. O supervisor morre com a shell (EOF no stdin + PDEATHSIG) e o próximo supervisor remove órfãos ao iniciar. Teste na Task 5.
2. **Troca de tema (`omarchy-theme-bg-set`):** o plugin apaga as escolhas por monitor, e o supervisor precisa receber `want ""` e encerrar os renderers. Teste na Task 6.
3. **Monitor desconectado e reconectado:** o renderer daquele monitor para na hora (sem esperar N) e volta quando o monitor reaparece. Testes nas Tasks 2 e 5.
4. **Projeto quebrado que derruba o renderer:** no máximo 3 reinícios em 60 s. Depois disso fica a foto, com um aviso só. Teste na Task 5.
5. **Linha malformada no stdin ou projeto fora do Workshop:** o supervisor recusa, responde com `error` e segue rodando. Teste na Task 5.

---

### Task 1: Spike da captura `--screenshot`

**Files:**
- Create: `docs/superpowers/notes/2026-12-05-spike-screenshot.md`

Ninguém escreve código de produto nesta task. O Pedro vê o fundo piscar por alguns segundos num monitor; avise antes de rodar.

- [ ] **Step 1:** escolha uma cena do Workshop (`python3 -c "from atelier.core import *; print(workshop_items(Paths())[0]['project'])"`) e rode, com o per-monitor-background ainda ativo, no monitor que estiver sem cena:
  `time linux-wallpaperengine --silent --fps 30 --layer background --assets-dir <assets> --screen-root <monitor> --screenshot /tmp/claude-1000/still.png --bg <projeto>`
- [ ] **Step 2:** registre na nota: o processo sai sozinho depois da captura? Quanto tempo leva? Em que formato o arquivo sai (`file still.png`)? Passar `--screenshot-delay 30` muda a qualidade?
- [ ] **Step 3:** commit da nota (`docs: resultado do spike de --screenshot`).

A Task 4 funciona com qualquer resposta: se o processo **não** sai, o supervisor reinicia mesmo assim, sem `--screenshot`, assim que o arquivo aparece. A nota só fixa o `--screenshot-delay` usado na Task 4 (padrão: 5).

---

### Task 2: Regra por monitor (`scene_rules`)

**Files:**
- Create: `atelier/scene_rules.py`
- Test: `tests/core/test_scene_rules.py`

**Interfaces:**
- Produces:
  - `HOLD_SECONDS = 5.0`, `DEBOUNCE_SECONDS = 0.3`
  - `@dataclass(frozen=True) class Decision: live: frozenset[str]; covered_since: dict[str, float]; wake_at: float | None`
  - `decide(now: float, wants: dict[str, str], occupied_now: dict[str, bool], covered_since: dict[str, float], live: frozenset[str], suspended: bool, hold: float = HOLD_SECONDS) -> Decision`
  - `occupied` continua em `atelier/playback_policy.py`. Quem chama (Task 5) monta `occupied_now = {m['name']: occupied(m['name'], monitors, clients) for m in monitors}`.

Regra: um monitor que não está em `occupied_now` foi desconectado e sai de `live` na hora. Ocupado → guarda o início da cobertura; desliga quando `now - since >= hold`; se já estava desligado, continua desligado (não liga uma cena coberta). Livre → apaga a cobertura e fica em `live`. `suspended` → nada fica em `live`. `want == ""` → fora de `live`. `wake_at` = o menor `since + hold` entre os monitores ainda em `live` e cobertos, ou `None`.

- [ ] **Step 1: testes que falham**

```python
W = {'DP-1': '/p/1'}
def test_free_monitor_goes_live(self):
    d = decide(10.0, W, {'DP-1': False}, {}, frozenset(), False)
    self.assertEqual(d.live, {'DP-1'}); self.assertIsNone(d.wake_at)
def test_covered_less_than_hold_stays_live(self):
    d = decide(14.9, W, {'DP-1': True}, {'DP-1': 10.0}, frozenset({'DP-1'}), False)
    self.assertEqual(d.live, {'DP-1'}); self.assertEqual(d.wake_at, 15.0)
def test_covered_hold_reached_goes_still(self):
    d = decide(15.0, W, {'DP-1': True}, {'DP-1': 10.0}, frozenset({'DP-1'}), False)
    self.assertEqual(d.live, frozenset()); self.assertIsNone(d.wake_at)
def test_first_cover_records_time(self):
    d = decide(20.0, W, {'DP-1': True}, {}, frozenset({'DP-1'}), False)
    self.assertEqual(d.covered_since, {'DP-1': 20.0}); self.assertEqual(d.wake_at, 25.0)
def test_covered_and_off_stays_off(self):
    self.assertEqual(decide(30.0, W, {'DP-1': True}, {}, frozenset(), False).live, frozenset())
def test_uncover_clears_timer(self):
    d = decide(12.0, W, {'DP-1': False}, {'DP-1': 10.0}, frozenset({'DP-1'}), False)
    self.assertEqual(d.covered_since, {}); self.assertEqual(d.live, {'DP-1'})
def test_suspended_and_empty_want(self):
    self.assertEqual(decide(1.0, W, {'DP-1': False}, {}, frozenset(), True).live, frozenset())
    self.assertEqual(decide(1.0, {'DP-1': ''}, {'DP-1': False}, {}, frozenset(), False).live, frozenset())
def test_disconnected_goes_still_immediately(self):
    self.assertEqual(decide(1.0, W, {}, {}, frozenset({'DP-1'}), False).live, frozenset())
```

- [ ] **Step 2:** `python -m unittest tests.core.test_scene_rules -v` → FAIL (`ModuleNotFoundError`).
- [ ] **Step 3:** implemente `decide` (função pura, sem relógio próprio).
- [ ] **Step 4:** rode de novo → PASS.
- [ ] **Step 5:** `git commit -m "feat(motor): regra por monitor para ligar e desligar cenas"`

---

### Task 3: Eventos do Hyprland (`hypr_events`)

**Files:**
- Create: `atelier/hypr_events.py`
- Test: `tests/core/test_hypr_events.py`

**Interfaces:**
- Produces:
  - `RELEVANT = frozenset({'openwindow','closewindow','movewindow','movewindowv2','workspace','workspacev2','focusedmon','fullscreen','changefloatingmode','monitoradded','monitoraddedv2','monitorremoved','monitorremovedv2','activespecial','activespecialv2','minimized','pin'})`
  - `socket_path(env: Mapping[str, str]) -> Path`: `$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/.socket2.sock`. Sem uma das variáveis, levanta `AtelierError('Hyprland não encontrado.')`.
  - `split_events(buffer: bytes) -> tuple[list[str], bytes]`: nomes (antes de `>>`) das linhas completas que estão em `RELEVANT`, mais o resto incompleto.
  - `connect(env: Mapping[str, str]) -> socket.socket`: socket Unix não bloqueante.

- [ ] **Step 1: testes que falham**

```python
def test_split_keeps_partial_tail(self):
    names, rest = split_events(b'openwindow>>a,1,kitty,t\nactivewindow>>kitty,t\nclosewin')
    self.assertEqual(names, ['openwindow']); self.assertEqual(rest, b'closewin')
def test_socket_path(self):
    env = {'XDG_RUNTIME_DIR': '/run/user/1000', 'HYPRLAND_INSTANCE_SIGNATURE': 'abc'}
    self.assertEqual(socket_path(env), Path('/run/user/1000/hypr/abc/.socket2.sock'))
def test_socket_path_requires_env(self):
    with self.assertRaises(AtelierError): socket_path({})
def test_connect_reads_from_fake_server(self):  # socket Unix num TemporaryDirectory
    ...  # o servidor envia b'fullscreen>>1\n'; split_events do que for lido == ['fullscreen']
```

- [ ] **Step 2:** rode → FAIL.
- [ ] **Step 3:** implemente.
- [ ] **Step 4:** rode → PASS.
- [ ] **Step 5:** `git commit -m "feat(motor): leitura dos eventos do Hyprland"`

---

### Task 4: Renderers e fotos das cenas (`renderers`, `stills`)

**Files:**
- Create: `atelier/renderers.py`, `atelier/stills.py`
- Modify: `packaging/engine_bridge.py` (importa `renderer_command` de `atelier.renderers` e continua exportando o nome para `tests/core/test_engine_bridge.py`)
- Test: `tests/core/test_renderers.py`, `tests/core/test_stills.py`

**Interfaces:**
- Consumes: `reap_stale`, `_die_with_parent` de `atelier.playback_policy`.
- Produces:
  - `renderer_command(renderer, assets, screen, project, screenshot: Path | None = None, screenshot_delay: int = 5) -> list[str]`: o comando exato das Global Constraints. Com `screenshot`, acrescenta `--screenshot <path> --screenshot-delay <n>` antes de `--bg`.
  - `class RendererPool(executable: str, assets: Path, logdir: Path, lockdir: Path)`
    - `start(monitor: str, project: Path, screenshot: Path | None = None) -> None`: remove órfãos do monitor, pega o lock (`fcntl.flock` LOCK_EX|LOCK_NB, que levanta `AtelierError('Já existe um renderizador Atelier neste monitor.')`), abre o processo com PDEATHSIG, manda stdout/stderr para `logdir/<monitor>.log` e guarda um `os.pidfd_open`.
    - `stop(monitor: str, timeout: float = 3.0) -> None`: SIGTERM, espera, SIGKILL e solta o lock. Não faz nada se o monitor não tem renderer.
    - `stop_all() -> None`
    - `fds() -> dict[int, str]`: fd do pidfd → monitor, para o `selectors`.
    - `collect(monitor: str) -> int`: chamado quando o pidfd fica legível; faz `wait`, fecha o pidfd, solta o lock e devolve o código de saída.
    - `running() -> dict[str, Path]`
  - `still_path(cache: Path, project: Path) -> Path`: `cache / 'scene-stills' / f'{project.name}.png'`
  - `still_for(cache: Path, project: Path) -> Path`: a captura, se existe com tamanho > 0; senão, o `preview` do `project.json`, validado dentro do projeto como em `workshop_items`.

- [ ] **Step 1: testes que falham**

```python
def test_command_is_exact(self):
    self.assertEqual(renderer_command('/bin/lwe', Path('/a'), 'DP-1', Path('/p/9')),
        ['/bin/lwe','--silent','--no-fullscreen-pause','--fps','30','--disable-mouse','--layer','background',
         '--assets-dir','/a','--scaling','fill','--screen-root','DP-1','--bg','/p/9'])
def test_command_with_screenshot(self):
    cmd = renderer_command('/bin/lwe', Path('/a'), 'DP-1', Path('/p/9'), Path('/c/9.png'), 7)
    self.assertEqual(cmd[-6:], ['--screenshot','/c/9.png','--screenshot-delay','7','--bg','/p/9'])
# Pool com um renderer falso: um script em TemporaryDirectory que dorme 60 s.
def test_start_stop_releases_lock_and_process(self): ...   # stop() → processo some e o lock fica livre
def test_second_start_same_monitor_raises(self): ...       # AtelierError com a mensagem acima
def test_pidfd_readable_when_child_exits(self): ...        # o falso sai com código 3; select no fds() → collect('DP-1') == 3
def test_still_prefers_capture_then_preview(self): ...     # projeto falso com project.json {"preview":"p.jpg"}
def test_still_rejects_preview_outside_project(self): ...  # "preview":"../x.jpg" → AtelierError
```

- [ ] **Step 2:** rode `tests.core.test_renderers` e `tests.core.test_stills` → FAIL.
- [ ] **Step 3:** implemente os dois módulos e ajuste `engine_bridge.py`.
- [ ] **Step 4:** rode toda a pasta `tests/core` → PASS (inclui `test_engine_bridge` e `test_playback_policy`).
- [ ] **Step 5:** `git commit -m "feat(motor): conjunto de renderers por monitor e fotos das cenas"`

---

### Task 5: Supervisor de cenas

**Files:**
- Create: `atelier/supervisor.py`, `packaging/scene_supervisor.py` (entrada fina, igual à do `engine_bridge.py`: `sys.path`, `main()`, erro vai para stderr com saída 1)
- Test: `tests/core/test_supervisor.py`

**Interfaces:**
- Consumes: `decide`, `HOLD_SECONDS`, `DEBOUNCE_SECONDS` (Task 2); `connect`, `split_events` (Task 3); `RendererPool`, `still_path`, `still_for` (Task 4); `occupied`, `query` (`playback_policy`); `workshop_items`, `steam_libraries`, `Paths` (`core`).
- Produces (o protocolo da Task 6):
  - **Entrada (stdin, uma linha JSON por comando):** `{"cmd":"want","monitor":M,"project":P}` (P `""` limpa), `{"cmd":"suspend"}`, `{"cmd":"resume"}`, `{"cmd":"status"}`.
  - **Saída (stdout, uma linha JSON por evento, flush a cada linha):**
    - `{"monitor":M,"state":"live"}`: o renderer está vivo há `LIVE_AFTER = 1.0` s;
    - `{"monitor":M,"state":"still","still":PATH}`: enviada **antes** de encerrar o renderer; o encerramento vem `STOP_GRACE = 0.15` s depois;
    - `{"error":MSG,"monitor":M}` (o `monitor` é opcional);
    - `{"status":{"suspended":bool,"wants":{...},"live":[...]}}`.
  - `class Supervisor(pool, query, cache: Path, out: TextIO, clock=time.monotonic, projects: Callable[[], set[str]])`, com `handle_line(line: str) -> None`, `handle_events(names: list[str]) -> None`, `tick() -> float | None` (roda o que venceu e devolve quantos segundos faltam para o próximo prazo, ou `None`) e `run(stdin_fd: int, env: Mapping[str, str]) -> int`.

Comportamento que os testes fixam:
- Um `want` válido agenda uma reavaliação imediata; evento do Hyprland agenda para `now + DEBOUNCE_SECONDS`, e vários eventos juntos geram **uma** consulta.
- A reavaliação chama `query('monitors')` e `query('clients')` uma vez cada. Se a consulta falhar, mantém o estado atual.
- Monitor que entra em `live`: `pool.start(...)`, com `screenshot=still_path(...)` se a captura ainda não existe. Monitor que sai: emite `still` e agenda o `stop`.
- O renderer termina enquanto o monitor deveria estar em `live`: se a captura acabou de aparecer, reinicia **sem** `--screenshot` e sem contar como falha. Senão, conta a falha: até 3 em 60 s reinicia; na quarta emite `error` (uma vez) e `still`, e não tenta de novo até chegar um novo `want` para esse monitor.
- Ao iniciar, roda `reap_stale` em todos os monitores do `hyprctl`.
- EOF no stdin → `stop_all()` e sai com 0. SIGTERM → o mesmo.
- O socket do Hyprland caiu → tenta reconectar com prazo de 1 s, depois 2, 4, até 30 s (não é polling: é um prazo agendado só enquanto está desconectado).

- [ ] **Step 1: testes que falham.** Use `Supervisor` com `clock` falso, `query` falso, um `RendererPool` falso (que registra chamadas) e `io.StringIO`:

```python
def test_want_on_free_monitor_starts_and_reports_live(self):
    s.handle_line('{"cmd":"want","monitor":"DP-1","project":"/p/1"}'); clock.t = 0; s.tick()
    self.assertEqual(pool.started, [('DP-1', Path('/p/1'))])
    clock.t = 1.0; s.tick(); self.assertIn({'monitor':'DP-1','state':'live'}, lines(out))
def test_covered_for_hold_reports_still_then_stops(self):
    ...  # clients com janela no workspace do DP-1; eventos em t=2; em t=7.3 a linha 'still' sai antes de pool.stopped == ['DP-1']
def test_burst_of_events_queries_once(self):
    s.handle_events(['openwindow'] * 20); clock.t += .3; s.tick(); self.assertEqual(query.calls, ['monitors','clients'])
def test_idle_has_no_deadline(self):
    self.assertIsNone(s.tick())                       # nada pendente → select sem timeout
def test_suspend_stops_everything_resume_restarts(self): ...
def test_monitor_removed_stops_without_waiting(self): ...   # monitors sem DP-1 → stop no mesmo tick
def test_rejects_bad_input_and_keeps_running(self):
    for bad in ['{', '{"cmd":"want","monitor":"DP 1","project":"/p/1"}',
                '{"cmd":"want","monitor":"DP-1","project":"/etc"}', '{"cmd":"rm"}']:
        s.handle_line(bad)
    self.assertEqual(len([l for l in lines(out) if 'error' in l]), 4); self.assertEqual(pool.started, [])
def test_crash_loop_gives_up_after_three(self): ...         # 4 saídas com código 1 em 60 s → 1 'error' + 'still', 3 reinícios
def test_restart_after_screenshot_without_flag(self): ...   # saída 0 com a captura criada → start sem screenshot, sem 'error'
```

E um teste de integração com processos de verdade, no estilo de `test_renderer_dies_when_bridge_is_killed`. Use `PATH` com um `hyprctl` falso (script que imprime JSON fixo), um socket Unix falso no `HYPRLAND_INSTANCE_SIGNATURE` e um renderer falso via `ATELIER_RENDERER` (variável lida só por `scene_supervisor.py`; sem ela usa `shutil.which('linux-wallpaperengine')`). Cenários:
  - `kill -9` no supervisor → o renderer falso some em até 3 s;
  - fechar o stdin → o supervisor sai com 0 e não sobra filho.

- [ ] **Step 2:** rode `tests.core.test_supervisor` → FAIL.
- [ ] **Step 3:** implemente `Supervisor` e o laço `run` (`selectors.DefaultSelector` com stdin, o socket e `pool.fds()`; timeout = `tick()`).
- [ ] **Step 4:** rode toda a pasta `tests/core` → PASS.
- [ ] **Step 5:** `git commit -m "feat(motor): supervisor único de cenas guiado por eventos"`

---

### Task 6: Plugin `io.github.znyderw.atelier-background`

**Files:**
- Create: `packaging/background-plugin/manifest.json`, `packaging/background-plugin/Background.qml` (copiado de `~/.config/omarchy/plugins/io.github.jholloway12.per-monitor-background/Background.qml`), `packaging/background-plugin/scenes.js`, `packaging/background-plugin/LICENSE` (MIT do autor original, porque o arquivo parte do código dele)
- Test: `tests/ui/tst_scenes.qml`; atualizar `tests/ui/tst_bridge.qml` se `atelierCapabilities` mudar

**Interfaces:**
- Consumes: o protocolo da Task 5.
- Produces:
  - manifesto: `id` `io.github.znyderw.atelier-background`, `name` "Atelier Background", `kinds` `["service"]`, `entryPoints.service` `Background.qml`, `omarchy.clonedFrom` `omarchy.background`, `version` `0.1.0`;
  - `scenes.js` (`.pragma library`): `wantLine(monitor, project) -> string` (JSON + `"\n"`), `controlLine(cmd) -> string`, `parseLine(text) -> {kind: "state"|"error"|"status"|"ignore", monitor, state, still, message}`, `stillVisible(desiredProject, entry) -> bool` (verdadeiro se há projeto e `entry.state !== "live"`);
  - `atelierCapabilities` devolve `{version:1, apply:true, busy, paletteExit, engine:"supervisor"}`. O app só exige `version` e `apply`, então continua compatível.

Mudanças no `Background.qml` copiado:
- Remover `engineProc` e `engineStart` de cada painel.
- Um `Process` na raiz: `command: ["python3", root.sceneSupervisor]`, `stdinEnabled: true`, `stdout: SplitParser { onRead: data => root.onSupervisorLine(data) }`. Quando sai, um `Timer` de 2 s religa e reenvia todos os `want` e o `suspend` atual.
- `property var sceneState: ({})`, atualizado só por `parseLine`.
- Toda mudança de `desiredProject` de um painel (inclui a limpeza na troca de tema) → `wantLine(nome, desiredProject)`. `suspendEngine`/`resumeEngine` → `controlLine("suspend"|"resume")`, mantendo `engineSuspended`.
- Uma `Image` da foto por cima das imagens paradas: `visible: Scenes.stillVisible(desiredProject, root.sceneState[modelData.name])`, `asynchronous: true`, `cache: false`, sem animação ao aparecer. Assim a foto já está na tela antes do processo morrer.
- Mensagens de `error` → `notify-send "Wallpaper Engine" <mensagem>`, passada como argumento e nunca interpretada como markup.
- `sceneSupervisor` = `~/Projects/omarchy-wallpaper-manager/packaging/scene_supervisor.py`, montado a partir de `Quickshell.env("HOME")`.

- [ ] **Step 1: testes que falham** em `tests/ui/tst_scenes.qml`:

```qml
function test_want_line() { compare(Scenes.wantLine("DP-1", "/p/1"), '{"cmd":"want","monitor":"DP-1","project":"/p/1"}\n') }
function test_clear_on_theme_change() { compare(JSON.parse(Scenes.wantLine("DP-1", "")).project, "") }
function test_parse_state() { var r = Scenes.parseLine('{"monitor":"DP-1","state":"still","still":"/c/1.png"}'); compare(r.kind, "state"); compare(r.still, "/c/1.png") }
function test_parse_garbage_ignored() { compare(Scenes.parseLine("{").kind, "ignore"); compare(Scenes.parseLine('{"x":1}').kind, "ignore") }
function test_still_visible() {
    verify(Scenes.stillVisible("/p/1", undefined)); verify(Scenes.stillVisible("/p/1", {state:"still"}))
    verify(!Scenes.stillVisible("/p/1", {state:"live"})); verify(!Scenes.stillVisible("", {state:"still"})) }
```

- [ ] **Step 2:** `/usr/lib/qt6/bin/qmltestrunner -input tests/ui/tst_scenes.qml -o -,txt` → FAIL.
- [ ] **Step 3:** escreva `scenes.js`, o manifesto e as mudanças no `Background.qml`.
- [ ] **Step 4:** a suíte QML inteira → PASS. Depois, `qmllint` no `Background.qml` com os imports do Omarchy (`-I /usr/share/omarchy/shell`) sem erros novos em relação à cópia original.
- [ ] **Step 5:** `git commit -m "feat(motor): plugin de fundo do Atelier com supervisor único"`

---

### Task 7: Troca e rollback do plugin de fundo

**Files:**
- Create: `tools/background_switch.py`
- Modify: `atelier/core.py` (`Paths`: novo `atelier_plugin_dir`; `Paths.plugin` aponta para o `Background.qml` do plugin que estiver instalado e ativo, preferindo o do Atelier)
- Modify: `tools/activate.py` (a recuperação reativa o plugin ativo, não mais o per-monitor fixo)
- Test: `tests/core/test_background_switch.py`; atualizar `tests/core/test_activation.py`

**Interfaces:**
- Consumes: `Desktop.capabilities()`, `run`, `Paths`.
- Produces:
  - `OLD_ID = 'io.github.jholloway12.per-monitor-background'`, `NEW_ID = 'io.github.znyderw.atelier-background'`
  - `install(paths, root) -> Path`: copia `packaging/background-plugin` para `~/.config/omarchy/plugins/NEW_ID` (substitui a cópia anterior, nunca a pasta do OLD_ID).
  - `enable(paths, runner, sleep) -> dict`:
    1. backup de `~/.config/omarchy/shell.json` em `shell.json.bak-atelier-bg-<AAAAMMDD-HHMMSS>`;
    2. `omarchy plugin disable OLD_ID` e depois `omarchy plugin enable NEW_ID`;
    3. espera até 10 s por `capabilities()['engine'] == 'supervisor'`;
    4. se `bar.layout` do `shell.json` mudou, restaura o layout do backup (problema de reordenação visto em 04/12);
    5. se falhar, chama `rollback` e levanta `AtelierError('O fundo do Atelier não respondeu; o plugin anterior foi restaurado.')`.
  - `rollback(paths, runner, sleep) -> dict`: o inverso; confirma que `capabilities()` responde sem `engine`.
  - CLI: `background_switch.py install | enable | rollback | status`.

- [ ] **Step 1: testes que falham** com runner falso, como em `test_activation.py`:

```python
def test_enable_order_and_backup(self): ...       # comandos == [disable OLD, enable NEW]; existe shell.json.bak-atelier-bg-*
def test_enable_rolls_back_on_timeout(self): ...  # capabilities sem 'engine' → [disable OLD, enable NEW, disable NEW, enable OLD] + AtelierError
def test_enable_restores_bar_layout(self): ...    # runner falso muda bar.layout → o layout volta ao do backup
def test_install_never_touches_old_plugin(self): ...
def test_activate_recovers_active_plugin(self): ...  # NEW instalado e ativo → a recuperação chama enable NEW, não OLD
```

- [ ] **Step 2:** rode → FAIL.
- [ ] **Step 3:** implemente.
- [ ] **Step 4:** toda a pasta `tests/core` → PASS.
- [ ] **Step 5:** `git commit -m "feat(motor): troca atômica do plugin de fundo com rollback"`

---

### Task 8: Troca no desktop e critérios de aceite

Nada de código novo. Esta task faz a troca de verdade e mede. Combine com o Pedro antes do passo de troca: o fundo pisca e a shell recarrega.

- [ ] **Step 1:** rode as três suítes de teste (Global Constraints) → tudo passa.
- [ ] **Step 2:** `python3 tools/background_switch.py install && python3 tools/background_switch.py enable` → `status` mostra NEW ativo e `engine: supervisor`; a barra fica na mesma ordem.
- [ ] **Step 3: medir cada critério do design e anotar o resultado em `docs/VALIDATION.md`:**
  - cena coberta: janela no monitor → em até 7 s, `pgrep -af "linux-wallpaperengine.*--screen-root <mon>"` vazio, e `nvidia-smi --query-compute-apps=pid,used_memory --format=csv` sem o processo;
  - tela cheia no monitor 1 → a cena do monitor 2 continua animando (vista na tela);
  - desktop parado por 60 s: `pidstat -p <pid do supervisor> 60 1` com menos de 0,5% de CPU;
  - `pactl list sink-inputs` sem nenhum stream do linux-wallpaperengine;
  - `omarchy-theme-bg-set` troca o fundo e encerra as cenas; `omarchy restart shell` mantém o fundo por monitor e deixa `pgrep linux-wallpaperengine` igual a antes (sem órfãos);
  - GameMode: `omarchy-shell background suspendEngine` libera a VRAM (`nvidia-smi`) e `resumeEngine` religa;
  - o app Atelier e o painel da barra aplicam um wallpaper em cada monitor.
- [ ] **Step 4:** se algum critério falhar e não houver correção simples, rode `background_switch.py rollback` e registre o motivo.
- [ ] **Step 5:** commit de `docs/VALIDATION.md` (`docs: validação do motor de fundo próprio`). Atualize a memória `gaming-wallpaper-suspend` (a dependência do per-monitor-background acabou) e crie a sessão no Brain.
