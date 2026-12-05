# Atelier etapa 3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Painel da barra com a biblioteca inteira numa grade (favoritos → recentes → alfabética, abas por tipo, busca por nome e tags), selo de peso medido pelo supervisor, capas com smartcrop e `atelier-cli`.

**Architecture:** O supervisor de cenas ganha prazos de amostragem (5 s, só nos primeiros 30 s de cada renderer) e grava `~/.local/share/atelier/weights.json`. Um índice v2 (`atelier/index.py`) junta biblioteca, favoritos, recentes (`recent.json`, gravado por `Desktop.apply_wallpaper`), pesos e miniaturas smartcrop em `~/.cache/atelier/index.json`. O painel lê só esse arquivo; o `atelier-cli` aplica, sorteia e reindexa. O app mostra o selo e o filtro "esconder pesados".

**Tech Stack:** Python 3 (stdlib, unittest), PySide6/QML (qmltestrunner), Quickshell (plugin Omarchy), `vipsthumbnail`, `nvidia-smi`.

**Spec:** `docs/superpowers/specs/2026-12-05-atelier-etapa-3-design.md`

## Global Constraints

- Português do Brasil em todo texto visível; mensagens de erro em pt-BR.
- Todo texto vindo de arquivos (nomes, tags) em QML usa `textFormat: Text.PlainText`.
- Nenhum laço periódico: o supervisor só amostra em prazos de +5, +10, …, +30 s após cada início de renderer; fora disso nunca executa `nvidia-smi`.
- Amostragem: `SAMPLE_EVERY = 5.0`, `SAMPLE_WINDOW = 30.0`, `MIN_SAMPLES = 3`; `nvidia-smi -q -d PIDS` com timeout de 3 s.
- Níveis: Leve < 300 MiB e < 5%; Médio 300–700 MiB ou 5–15%; Pesado > 700 MiB ou > 15%; o nível é o pior dos dois; sem medição = `None`.
- Arquivos: `~/.local/share/atelier/weights.json` (só o supervisor escreve), `~/.local/share/atelier/recent.json` (até 50 ids, mais recente primeiro, lock `recent.lock`), `~/.cache/atelier/index.json` (versão 2).
- Pesos indexados pelo número do projeto Workshop (nome da pasta); recentes pelo id do item (`workshop:<n>`, `image:<sha256>`).
- Tipos: `imagens` = `Estático`, `cenas` = `Cena`, `vídeos` = `Vídeo`; `Estático` sempre `weight: null`.
- Miniaturas: `vipsthumbnail --smartcrop attention -s 640x360`, token `640x360-smart-v2`, fallback ffmpeg atual.
- Não quebrar o motor de fundo da etapa 2 (`--silent`, 5 s coberto, foto por cima, GameMode, limite de quedas). Todos os testes existentes continuam passando.
- Testes: `python -m unittest discover -s tests/core`; `QT_QPA_PLATFORM=offscreen QT_QPA_PLATFORMTHEME= QT_QUICK_BACKEND=software /usr/lib/qt6/bin/qmltestrunner -input tests/ui -o -,txt`; `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests/qt`.
- Commits terminam com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Nunca `git add -A`; nunca push.

## Review Focus

1. Renderer que sai (coberto, crash, monitor desligado) antes de +30 s: amostras pendentes canceladas; grava só com ≥ 3 amostras; nenhuma amostra posterior com PID morto ou reaproveitado.
2. `nvidia-smi` ausente, lento ou sem o PID: amostra inválida, nenhum erro emitido ao plugin, supervisor não trava além de 3 s.
3. `weights.json`/`recent.json` corrompidos ou de formato inesperado: leitura devolve vazio, nada quebra; a próxima gravação substitui.
4. Item favorito que também é recente aparece uma vez só, no grupo dos favoritos; id de recente que não existe mais na biblioteca é ignorado.
5. Nome ou tag com `<b>`/`&` aparece literal no painel e no app.

---

### Task 1: Módulo de peso (`atelier/weight.py`)

**Files:**
- Create: `atelier/weight.py`
- Test: `tests/core/test_weight.py`

**Interfaces:**
- Produces:
  - `SAMPLE_EVERY = 5.0`, `SAMPLE_WINDOW = 30.0`, `MIN_SAMPLES = 3`
  - `parse_pids(text: str) -> dict[int, int]` — PID → MiB, a partir da saída de `nvidia-smi -q -d PIDS`.
  - `process_tree(pid: int, proc: Path = Path('/proc')) -> set[int]` — o PID e descendentes via `<proc>/<pid>/task/*/children`; PID inexistente → `set()`.
  - `cpu_ticks(pids: set[int], proc: Path = Path('/proc')) -> int` — soma de `utime+stime` (campos 14 e 15 de `stat`, contando depois do `)` final do nome).
  - `query_vram(run=subprocess.run) -> dict[int, int]` — roda `['nvidia-smi','-q','-d','PIDS']` com `timeout=3`; qualquer erro → `{}`.
  - `level(entry: dict | None) -> str | None` — `'leve'|'médio'|'pesado'|None`.
  - `class WeightStore(path: Path)`: `load() -> dict[str, dict]` (arquivo ausente/ inválido → `{}`; descarta entradas sem `vram_mib` int e `cpu_pct` número); `record(project_id: str, vram_mib: int, cpu_pct: float, samples: int, now: datetime | None = None) -> None` (gravação atômica com `atomic_json`, preserva as outras entradas, `measured` em ISO-8601 UTC).
  - `weights_path(paths) -> Path` = `paths.data/'weights.json'`.

- [ ] **Step 1: Write the failing tests** em `tests/core/test_weight.py`:
  - `test_parse_pids_reads_graphics_processes`: com um texto no formato real (blocos `Process ID : 9938` / `Type : C+G` / `Used GPU Memory : 44 MiB`, mais um bloco `Type : G` com `155 MiB`), `parse_pids` devolve `{9938: 44, 1001: 155}`.
  - `test_parse_pids_ignores_garbage`: `parse_pids('')` e um texto sem `Process ID` → `{}`; um bloco com `Used GPU Memory : N/A` é ignorado.
  - `test_process_tree_follows_children`: diretório falso `proc/10/task/10/children` com `"11 12"`, `proc/11/task/11/children` com `"13"`, `proc/12/...` e `proc/13/...` vazios → `{10,11,12,13}`; PID 99 inexistente → `set()`.
  - `test_cpu_ticks_sums_utime_stime`: `stat` falso `"10 (linux wall) S 1 ... "` com utime=100 e stime=50 no PID 10 e 7/3 no PID 11 → `160`; nome com espaço e parêntese é tratado.
  - `test_query_vram_handles_failure`: `run` que levanta `FileNotFoundError` → `{}`; `run` que levanta `subprocess.TimeoutExpired` → `{}`; `run` que devolve objeto com `stdout` do texto real → mapa esperado. Verifica que o argv é `['nvidia-smi','-q','-d','PIDS']` e `timeout=3`.
  - `test_level_thresholds`: `{'vram_mib':299,'cpu_pct':4.9}`→`'leve'`; `300`/`1.0`→`'médio'`; `700`/`1.0`→`'médio'`; `701`/`1.0`→`'pesado'`; `100`/`5.0`→`'médio'`; `100`/`15.1`→`'pesado'`; `None`→`None`.
  - `test_store_roundtrip_and_corruption`: `record('123', 812, 9.04, 6, now=datetime(2026,12,5,12,0,tzinfo=timezone.utc))` e depois `load()['123']` == `{'vram_mib':812,'cpu_pct':9.0,'measured':'2026-12-05T12:00:00Z','samples':6}` (cpu arredondado a 1 casa); arquivo com `"{"` → `load()=={}` e `record` seguinte grava normalmente; entrada `{'vram_mib':'x'}` é descartada no `load`.
- [ ] **Step 2:** `python -m unittest tests.core.test_weight -v` → FAIL (módulo ausente).
- [ ] **Step 3:** Implementar `atelier/weight.py` com as interfaces acima. Usar `read_json`/`atomic_json` de `atelier.core`.
- [ ] **Step 4:** `python -m unittest tests.core.test_weight -v` → PASS.
- [ ] **Step 5: Commit**
```bash
git add atelier/weight.py tests/core/test_weight.py
git commit -m "feat(peso): leitura do nvidia-smi, árvore de processos, níveis e store"
```

### Task 2: Amostragem no supervisor

**Files:**
- Modify: `atelier/renderers.py` (novo `RendererPool.pid(monitor) -> int | None`)
- Modify: `atelier/supervisor.py`
- Modify: `packaging/scene_supervisor.py` (passa o sampler real)
- Test: `tests/core/test_supervisor.py`, `tests/core/test_renderers.py`

**Interfaces:**
- Consumes: Task 1 (`SAMPLE_EVERY`, `SAMPLE_WINDOW`, `MIN_SAMPLES`, `query_vram`, `process_tree`, `cpu_ticks`, `WeightStore`, `weights_path`).
- Produces:
  - `RendererPool.pid(monitor) -> int | None`.
  - `class Sampler` em `atelier/supervisor.py` (ou `atelier/weight.py`, à escolha do implementador) com `vram(pids: set[int]) -> int | None` (soma das MiB dos pids presentes no `query_vram()`; nenhum presente → `None`), `ticks(pids) -> int`, `tree(pid) -> set[int]`, e `store: WeightStore`.
  - `Supervisor(..., sampler=None)` — novo parâmetro opcional; `None` = sem medição (os testes existentes continuam sem mudança).

Comportamento:
- Depois de `pool.start` bem-sucedido em `_start`, registrar `self.sampling[monitor] = {'project': <Path>, 'pid': pool.pid(monitor), 'next': now + SAMPLE_EVERY, 'end': now + SAMPLE_WINDOW, 'ticks': sampler.ticks(tree) , 'at': now, 'vram': 0, 'cpu': 0.0, 'n': 0}`.
- `tick()` processa os `next` vencidos: se o PID ainda é o do pool para aquele monitor, mede VRAM (`vram(tree)`) e CPU (`(ticks_agora - ticks_antes) / os.sysconf('SC_CLK_TCK') / (now - at) * 100`); amostra válida só com VRAM não-`None`; atualiza picos e `n`; agenda `next += SAMPLE_EVERY` enquanto `next <= end`. Ao passar de `end`: finaliza.
- Finalizar = se `n >= MIN_SAMPLES`, `store.record(project.name, vram, cpu, n)`; remover a entrada. Também finaliza quando o renderer daquele monitor para (`pool.stop` em `_apply`, `stop_at` vencido, `handle_exit`) — antes de `stop`/`collect`.
- Os `next` pendentes entram na lista de prazos que `tick()` devolve.
- Exceções do sampler (OSError, ValueError) nunca escapam: a amostra conta como inválida.
- `packaging/scene_supervisor.py` cria `Sampler(WeightStore(weights_path(p)))` e passa `sampler=`.

- [ ] **Step 1: Write the failing tests** em `tests/core/test_supervisor.py`, com um `FakeSampler` (vram fixo configurável, ticks controláveis, `store` falso que guarda as chamadas `record`) e o `Pool` falso ganhando `pid(monitor)` (ex.: `1000 + len(started)`):
  - `test_samples_every_five_seconds_for_thirty`: want + avaliação liga o renderer em t=0; avançar o relógio de 5 em 5 até 35 chamando `tick()`; o sampler mediu 6 vezes (t=5…30); `record` chamado uma vez com `('<nome da pasta>', vram, cpu, 6)`; nenhuma medição depois de t=30.
  - `test_tick_deadline_includes_next_sample`: logo após o início, `tick()` devolve ≤ 5.0.
  - `test_stop_before_min_samples_records_nothing`: renderer parado (monitor coberto além do HOLD, ou `want` vazio) em t=12 → 2 amostras, `record` não chamado, nenhuma amostra depois.
  - `test_stop_after_three_samples_records_partial`: parado em t=16 → `record(..., samples=3)`.
  - `test_invalid_vram_not_counted`: sampler devolve `None` → após t=30 `record` não chamado.
  - `test_sampler_errors_do_not_escape`: `vram` levanta `OSError` → `tick()` não levanta e nada é gravado.
  - `test_no_sampler_no_sampling`: `Supervisor(...)` sem `sampler` funciona como antes (um teste existente qualquer cobre; adicionar asserção de que `tick()` sem renderers devolve `None`).
  - `test_restart_resets_window`: crash (`handle_exit`) em t=10 com reinício → nova janela começa no reinício; o pico da execução interrompida não é gravado (2 amostras).
  - Em `tests/core/test_renderers.py`: `test_pid_reports_running_process` (`pid` do monitor iniciado == `proc.pid`; monitor desconhecido → `None`).
- [ ] **Step 2:** `python -m unittest tests.core.test_supervisor tests.core.test_renderers -v` → FAIL nos novos.
- [ ] **Step 3:** Implementar conforme o comportamento acima.
- [ ] **Step 4:** `python -m unittest discover -s tests/core` → todos PASS.
- [ ] **Step 5: Commit**
```bash
git add atelier/renderers.py atelier/supervisor.py packaging/scene_supervisor.py tests/core/test_supervisor.py tests/core/test_renderers.py
git commit -m "feat(peso): supervisor mede VRAM e CPU nos primeiros 30 s de cada renderer"
```

### Task 3: Recentes

**Files:**
- Create: `atelier/recent.py`
- Modify: `atelier/core.py` (`Desktop.apply_wallpaper` registra o id)
- Test: `tests/core/test_recent.py`, `tests/core/test_services.py` (se já testa `apply_wallpaper`)

**Interfaces:**
- Produces:
  - `recent_path(paths) -> Path` = `paths.data/'recent.json'`
  - `load_recent(paths) -> list[str]` — arquivo ausente/inválido → `[]`; só strings; no máximo 50.
  - `push_recent(paths, item_id: str) -> None` — sob `lock(paths.data/'recent.lock')`: remove o id se existir, insere no início, corta em 50, grava atômico.
- `Desktop.apply_wallpaper` chama `push_recent(self.p, item['id'])` imediatamente antes de cada `return response` de sucesso. Falha ao gravar recentes (OSError) não derruba a aplicação.

- [ ] **Step 1: Write the failing tests:**
  - `test_push_moves_to_front_and_caps`: push de `a`,`b`,`a` → `['a','b']`; 60 pushes distintos → 50 itens, o último empurrado primeiro.
  - `test_load_tolerates_garbage`: arquivo `"{"` → `[]`; `["a", 3, null]` → `['a']`.
  - `test_apply_records_recent`: seguindo o padrão de teste existente de `Desktop.apply_wallpaper` (runner falso e `background-monitors.json` falso), uma aplicação confirmada deixa `load_recent(paths) == [item['id']]`; uma aplicação recusada pela shell não grava.
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** `python -m unittest discover -s tests/core` → PASS.
- [ ] **Step 5: Commit**
```bash
git add atelier/recent.py atelier/core.py tests/core/test_recent.py tests/core/test_services.py
git commit -m "feat: lista de recentes gravada a cada wallpaper aplicado"
```

### Task 4: Miniaturas com smartcrop

**Files:**
- Modify: `atelier/thumbnails.py`
- Test: `tests/core/test_thumbnails.py`

**Interfaces:**
- `ThumbnailCache(directory, run=subprocess.run)` — `run` injetável.
- `get(source) -> Path` gera com `['vipsthumbnail', str(source), '--smartcrop', 'attention', '-s', '640x360', '-o', '<tmp>.png']` (saída num arquivo temporário no próprio diretório do cache e `os.replace` para o alvo); valida a assinatura PNG; se o vips falhar (erro, timeout 15 s, saída inválida), usa o ffmpeg atual. Token: `f'{source}:{size}:{mtime_ns}:640x360-smart-v2'`.

- [ ] **Step 1: Write the failing tests:**
  - `test_uses_vips_smartcrop`: `run` falso que grava um PNG mínimo válido no caminho após `-o` → `get` devolve um `.png` existente; o primeiro argv é `vipsthumbnail` com `--smartcrop attention -s 640x360`.
  - `test_falls_back_to_ffmpeg`: `run` falso que falha para `vipsthumbnail` e devolve PNG em `stdout` para `ffmpeg` → `get` funciona e o segundo argv começa com `ffmpeg`.
  - `test_cache_hit_skips_tools`: segunda chamada para a mesma fonte não chama `run`.
  - `test_real_vips_crops_to_16_9` (pular com `skipUnless(shutil.which('vipsthumbnail'))`): imagem 1000x1000 gerada pelo próprio vips (`vips black`) ou um PNG fixo em `tests/fixtures` → miniatura com 640x360 (ler largura/altura do cabeçalho IHDR).
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** `python -m unittest discover -s tests/core` e `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests/qt` → PASS.
- [ ] **Step 5: Commit**
```bash
git add atelier/thumbnails.py tests/core/test_thumbnails.py
git commit -m "feat: miniaturas com recorte smartcrop do vips"
```

### Task 5: Índice v2 (`atelier/index.py`)

**Files:**
- Create: `atelier/index.py`
- Test: `tests/core/test_index.py`

**Interfaces:**
- Consumes: Task 1 (`WeightStore`, `weights_path`, `level`), Task 3 (`load_recent`), Task 4 (`ThumbnailCache`), `Library`, `Store`, `Desktop.monitors`, `read_json`, `atomic_json`.
- Produces:
  - `TAG_NAMES` (movido de `tools/panel.py`, mesmo conteúdo).
  - `index_path(paths) -> Path` = `paths.cache/'index.json'`.
  - `weight_for(item: dict, weights: dict) -> dict | None` — `None` para `Estático` ou sem medição; senão `{'level', 'vram_mib', 'cpu_pct', 'measured'}`; chave = `Path(item['project']).name`.
  - `search_text(item: dict) -> str` — nome + tags do `project.json` (originais e `TAG_NAMES`), minúsculas, separadas por espaço; locais só o nome.
  - `order(items: list[dict], favorites: dict, recent: list[str]) -> list[dict]` — favoritos (entre eles, também por recente e depois nome), depois recentes por posição, depois o resto por nome (`unicodedata` NFKD sem acento, `casefold`). Ids de `recent` ausentes são ignorados.
  - `build_index(paths, monitors=None, thumbs=None) -> dict` — documento versão 2 do spec, seção 2 (`version`, `generated`, `current`, `items` com `id,name,origin,kind,thumb,favorite,recent,search,weight`). `current` com a mesma regra de `tools/panel.py build`. Miniaturas em paralelo (`ThreadPoolExecutor(max_workers=os.cpu_count() or 2)`); falha na miniatura → `thumb` = caminho original.
  - `write_index(paths) -> Path` — `atomic_json(index_path(paths), build_index(paths))` sob `lock(paths.cache/'index.lock')`.

- [ ] **Step 1: Write the failing tests** com `Paths(home=tmp)`, um Workshop falso (`.local/share/Steam/steamapps/workshop/content/431960/<n>/project.json` com `type`, `title`, `preview`, `tags`) e imagens locais em `~/Wallpapers`; `thumbs` falso que devolve o próprio caminho; `monitors` falso:
  - `test_order_favorites_recent_alpha`: itens `Zeta`, `alfa`, `Beta`, `Éden`; favorito `Zeta`; recentes `[Beta, Zeta]` → ordem `Zeta, Beta, alfa, Éden`; `Zeta` aparece uma vez.
  - `test_recent_rank_and_missing_ids`: `recent` com id inexistente no início → ignorado; `recent` de `Beta` = 0 no índice (posição entre os existentes).
  - `test_search_includes_tags_and_translation`: tag `Medieval` → `search` contém `medieval`; tag `Vehicle` → contém `vehicle` e `veículos`; item local → só o nome em minúsculas.
  - `test_weight_only_for_measured_scenes_and_videos`: `weights.json` com o projeto da cena → `weight.level == 'pesado'` para 812 MiB; cena sem medição → `None`; imagem local → `None`.
  - `test_document_shape_version_2`: `build_index` devolve `version == 2`, `items` com exatamente as chaves do spec, `current` mapeando monitor → id.
  - `test_write_index_atomic`: `write_index` cria `~/.cache/atelier/index.json` legível com `json.loads`.
  - `test_markup_kept_literal`: título `"<b>X</b> & Y"` sai igual em `name` (sem escape no índice; quem exibe usa PlainText).
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** `python -m unittest discover -s tests/core` → PASS.
- [ ] **Step 5: Commit**
```bash
git add atelier/index.py tests/core/test_index.py
git commit -m "feat: índice v2 com ordem, busca, recentes e peso"
```

### Task 6: `atelier-cli`

**Files:**
- Create: `atelier/cli.py`, `atelier-cli` (executável na raiz, `#!/usr/bin/env python3`, insere a raiz no `sys.path` e chama `atelier.cli.main`)
- Delete: `tools/panel.py`
- Test: `tests/core/test_cli.py`

**Interfaces:**
- Consumes: Task 5 (`write_index`, `build_index`), `Library`, `Store`, `Desktop`, `run`.
- Produces: `main(argv: list[str], paths=None, desktop_factory=None, rng=random) -> int` com subcomandos:
  - `apply <id> [--monitor M]` → `Desktop(paths, store, enabled=True).apply_wallpaper(item, M)` e depois `write_index`.
  - `random [--kind imagens|cenas|videos|favoritos] [--monitor M]` → sorteia com `rng.choice` entre os itens do tipo, excluindo o atual do monitor quando houver outro; aplica como `apply`.
  - `current [--monitor M]` → imprime `<id>\t<nome>` (ou nada e código 0 se fora da biblioteca).
  - `reindex` → `write_index`, imprime o caminho.
  - `--monitor` omitido → monitor com `focused: true` de `hyprctl -j monitors` (via `Desktop.monitors()` ou `run`); nenhum focado → erro.
  - Monitor validado com `[A-Za-z0-9_.:-]+`. Erros (`AtelierError`, argumentos inválidos) → mensagem em pt-BR em stderr, código 1, sem traceback.

- [ ] **Step 1: Write the failing tests** com `desktop_factory` falso (registra `apply_wallpaper(item, monitor)`, `monitors()` devolve `[{'name':'DP-1','focused':True},{'name':'HDMI-A-1','focused':False}]`) e uma biblioteca falsa em `tmp`:
  - `test_apply_uses_focused_monitor_and_reindexes`: `main(['apply', id])` → aplica em `DP-1`, código 0, `index.json` existe.
  - `test_apply_unknown_id_fails_cleanly`: código 1, stderr contém `Wallpaper não encontrado`, sem `Traceback`.
  - `test_random_kind_and_avoids_current`: `--kind cenas` com duas cenas, a atual em `DP-1` → aplica a outra; com uma cena só → aplica ela mesma.
  - `test_random_favorites`: `--kind favoritos` sem favoritos → código 1 com mensagem `Nenhum wallpaper` .
  - `test_current_prints_id_and_name`.
  - `test_invalid_monitor_rejected`: `--monitor 'a;b'` → código 1.
  - `test_executable_runs`: `subprocess.run([ROOT/'atelier-cli','--help'])` → código 0.
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3:** Implementar; remover `tools/panel.py` (`git rm`); procurar referências restantes (`grep -rn "tools/panel.py\|panel-index"`) fora de `docs/` e do `Panel.qml` (que muda na Task 8).
- [ ] **Step 4:** `python -m unittest discover -s tests/core` → PASS.
- [ ] **Step 5: Commit**
```bash
git add atelier/cli.py atelier-cli tests/core/test_cli.py
git rm tools/panel.py
git commit -m "feat: atelier-cli (apply, random, current, reindex) no lugar de tools/panel.py"
```

### Task 7: App — selo de peso, detalhes, filtro e reindex

**Files:**
- Modify: `atelier/service.py` (snapshot com `weight` por item; reindex em segundo plano após `favorite`, `import`, `remove`, `wallhaven`)
- Modify: `ui/front/Style.qml` (`weightBadge(item)`, `weightLine(item)`)
- Modify: `ui/front/LibraryPage.qml` (selo, linha de peso nos detalhes, filtro "esconder pesados")
- Test: `tests/core/test_services.py`, `tests/ui/tst_front.qml` (ou novo `tests/ui/tst_weight.qml`)

**Interfaces:**
- Consumes: Task 1 (`WeightStore`, `weights_path`), Task 5 (`weight_for`, `write_index`).
- `Service.snapshot()['wallpapers'][i]['weight']` = `weight_for(item, weights)` (lido uma vez por snapshot).
- Reindex: `Service._reindex_later()` inicia uma `threading.Thread(daemon=True)` que chama `write_index(self.p)`; exceções vão para `atelier.log`; no máximo uma thread ao mesmo tempo (se já houver uma rodando, marca para rodar de novo ao terminar).
- `Style.weightBadge(item)` → `''` sem peso, senão `'leve'|'médio'|'pesado'`. O card mostra `Style.kindBadge(kind) + (peso ? ' · ' + peso : '')`.
- `Style.weightLine(item)` → `'peso: pesado · 812 MiB de vídeo · 9% de CPU · medido em 05/12'`; sem peso e item não estático → `'peso: ainda não medido — aplique para medir'`; estático → `''`.
- Filtro: `property bool hideHeavy: false`; no menu de filtros, `Action { text: (page.hideHeavy ? '■ ' : '□ ') + 'esconder pesados' }`; `shown` exclui `w.weight && w.weight.level === 'pesado'` quando ligado; o indicador `filtros •` também considera `hideHeavy`.

- [ ] **Step 1: Write the failing tests:**
  - Python: `test_snapshot_includes_weight` (Workshop falso + `weights.json` → item da cena com `weight.level`; imagem com `weight` `None`); `test_favorite_triggers_reindex` (patch de `write_index`; após `dispatch('favorite', …)` e `join` da thread, foi chamado).
  - QML: `test_weight_badge` (`Style.weightBadge({weight:{level:'pesado'}}) === 'pesado'`, `({}) === ''`); `test_weight_line` (cena medida → texto completo com `812 MiB de vídeo`, `9% de CPU`, `medido em 05/12`; cena sem peso → `ainda não medido`; estático → `''`).
- [ ] **Step 2:** rodar → FAIL.
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** as três suítes → PASS.
- [ ] **Step 5: Commit**
```bash
git add atelier/service.py ui/front/Style.qml ui/front/LibraryPage.qml tests/core/test_services.py tests/ui/
git commit -m "feat(app): selo de peso nos cards e detalhes, filtro esconder pesados"
```

### Task 8: Painel — grade única, abas, busca por tags, peso

**Files:**
- Create: `packaging/panel-plugin/panelmodel.js` (funções puras)
- Modify: `packaging/panel-plugin/Panel.qml`
- Test: `tests/ui/tst_panel.qml`

**Interfaces:**
- Consumes: índice v2 (Task 5), `atelier-cli` (Task 6).
- `panelmodel.js` (`.pragma library`):
  - `TABS = ['todos','imagens','cenas','vídeos','★']`
  - `filterItems(items, tab, query)` — aba (`imagens`→`Estático`, `cenas`→`Cena`, `vídeos`→`Vídeo`, `★`→`favorite`), depois `query` (minúsculas, sem espaços nas pontas) contida em `item.search`; preserva a ordem do índice.
  - `nextTab(tab, step)` — circular, `step` = +1/-1.
  - `weightText(item)` — `''` sem peso; senão `'pesado · 812 MiB'`.
  - `validIndex(doc)` — `true` só para `version === 2` com `items` array e `current` objeto.
- `Panel.qml`:
  - `helper` → `home + "/Projects/omarchy-wallpaper-manager/atelier-cli"`; `indexPath` → `home + "/.cache/atelier/index.json"`; reindex = `[helper, "reindex"]`; apply = `[helper, "apply", id, "--monitor", monitor]`.
  - Remove `category`, `categories`, "‹ categorias" e `cats`. `shown = filterItems(index.items, tab, query)`.
  - Linha de abas entre "EM USO" e a busca, no estilo das abas de monitor (texto mono 12, sublinhado ciano na ativa, clicável). `Tab`/`Shift+Tab` (via `Keys` no `PanelKeyCatcher` ou `onTextKey "\t"`, o que o `PanelKeyCatcher` permitir) trocam de aba e zeram o cursor.
  - "EM USO": `kindLabel(item) + (weightText ? ' · ' + weightText : '')`.
  - Card: selo de tipo + ` · <nível>` quando houver peso; `★` no canto direito para favoritos; todo texto `PlainText` (inclusive o selo).
  - `r` e "⤮ aleatório" sorteiam entre `shown`; `s` sorteia em `index.items`.
  - Rodapé: `↵ aplicar   r aleatório   tab filtro   / buscar   esc fechar`.
  - `open()` zera aba (`todos`), busca e cursor.
  - `parse` usa `validIndex`; inválido → "atualizando…" e reindex.
  - Rótulo da seção: `"<aba> " + shown.length` ou `"resultados " + shown.length` com busca.

- [ ] **Step 1: Write the failing tests** em `tests/ui/tst_panel.qml` importando `../../packaging/panel-plugin/panelmodel.js`:
  - `test_filter_by_tab` (3 itens de tipos diferentes + 1 favorito; cada aba devolve o esperado, `todos` devolve todos em ordem).
  - `test_filter_query_in_tab` (`cenas` + `"medi"` acha só a cena com `search` contendo `medieval`; `"  MEDI "` igual).
  - `test_next_tab_wraps` (`nextTab('★',1)==='todos'`, `nextTab('todos',-1)==='★'`).
  - `test_weight_text` (`{weight:{level:'pesado',vram_mib:812}}` → `'pesado · 812 MiB'`; sem peso → `''`).
  - `test_valid_index` (v2 ok; v1 com `categories` → `false`; lixo → `false`).
- [ ] **Step 2:** qmltestrunner → FAIL.
- [ ] **Step 3:** Implementar `panelmodel.js` e as mudanças do `Panel.qml`.
- [ ] **Step 4:** as três suítes → PASS.
- [ ] **Step 5: Commit**
```bash
git add packaging/panel-plugin/panelmodel.js packaging/panel-plugin/Panel.qml tests/ui/tst_panel.qml
git commit -m "feat(painel): grade única com abas, busca por tags e selo de peso"
```

### Task 9: Implantação e verificação ao vivo (controlador, com o Pedro)

**Files:**
- Modify: `docs/VALIDATION.md` (seção "Etapa 3 — 2026-12-05")

- [ ] **Step 1:** Backup de `~/.config/omarchy/plugins/io.github.znyderw.atelier/` em `~/.local/share/atelier/backups/panel-plugin-<data>/`; copiar `packaging/panel-plugin/*` para lá; `omarchy-shell shell rescanPlugins` (ou `omarchy restart shell` se o painel não recarregar).
- [ ] **Step 2:** Reiniciar o supervisor de fundo para pegar o código novo (`omarchy restart shell`), conferir que as escolhas por monitor continuam.
- [ ] **Step 3:** `./atelier-cli reindex` e medir: `time` de abertura do painel com o índice pronto (< 300 ms), ordem favoritos → recentes.
- [ ] **Step 4:** Aplicar uma cena, esperar 35 s, conferir `weights.json` contra `nvidia-smi -q -d PIDS` no mesmo momento (≤ 10% de diferença); com `strace -f -e trace=execve -p <supervisor>` por 60 s depois disso, nenhum `nvidia-smi`.
- [ ] **Step 5:** `pidstat -p <supervisor> 1 60` com o desktop parado < 0,5%.
- [ ] **Step 6:** Pedir ao Pedro para conferir no painel: abas, `Tab`, busca "medieval", `r`, selo de peso, e no app o selo e "esconder pesados".
- [ ] **Step 7:** Registrar os números em `docs/VALIDATION.md` e commitar.
```bash
git add docs/VALIDATION.md
git commit -m "docs: validação da etapa 3"
```
