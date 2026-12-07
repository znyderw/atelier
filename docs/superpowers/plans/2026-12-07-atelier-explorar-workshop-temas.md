# Explorar: Workshop, temas e limpeza das cópias — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Buscar e instalar itens do Workshop e temas da página do Omarchy dentro do Explorar, remover os dois pelo app, e parar o acúmulo de cópias `atelier-applied-*`.

**Architecture:** Rede e git ficam em Python (`atelier/workshop.py`, `atelier/omarchy_themes.py`) atrás de um `Explorer(QObject)` com executor próprio de uma thread, para não bloquear a fila única do `Backend`. Ações curtas de estado (`rescan`, `workshopRemovable`, `removeUserTheme`) ficam no `Service.dispatch`, na fila única; `rescan` e `workshopRemovable` usam um caminho silencioso novo (`Backend.quiet`). As cópias de tema passam a usar uma galeria por conteúdo com hard links e uma limpeza depois de cada aplicação.

**Tech Stack:** Python 3 stdlib (urllib, subprocess, html.parser/re), PySide6, QML (Qt 6), unittest, qmltestrunner.

**Spec:** `docs/superpowers/specs/2026-12-07-atelier-explorar-workshop-design.md`

## Global Constraints

- Sem dependências novas; rede só com `urllib` da stdlib.
- A chave da Steam (`~/.config/atelier/steam-api-key`) nunca aparece em interface QML, mensagens de erro, `atelier.log`, repositório, testes (usar chave falsa `TESTKEY123`) ou no cofre.
- HTTPS fixo: `api.steampowered.com` (Workshop), `omarchy.org` (lista de temas); timeout de 10 s; resposta até 2 MB (2 * 1024 * 1024 bytes).
- Mensagens de erro de rede são frases fixas em pt-BR; nunca incluem texto de exceção, URL ou corpo da resposta.
- Workshop: `appid=431960`, `numperpage=24`, só itens com tag `Everyone` e tipo `Scene` ou `Video`.
- Miniaturas e capturas só em memória (nenhum cache em disco de imagem remota).
- Instalar (Workshop ou tema) nunca aplica nada sozinho.
- Nunca tocar em pastas de tema sem `.atelier-owned.json` na limpeza; remoções de tema vão para `~/.local/share/atelier/trash/`.
- Texto da interface em pt-BR, minúsculo, no estilo da página Explorar atual; só a interface nova (`ui/front/`), a antiga (`ui/Main.qml`) não muda.
- Commits terminam com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; nada de push.

## Review Focus

1. Erro de rede/HTTP contendo a URL com a chave (ex.: `URLError` com a URL) → a mensagem e o log não podem conter `TESTKEY123` nem `key=` (teste na Task 1).
2. A página de temas muda de formato e nenhum card casa → erro "não foi possível ler a lista de temas." em vez de grade vazia silenciosa, e o cache antigo continua valendo (teste na Task 3).
3. Clonar um repositório que não é tema, ou que já existe, ou cujo clone falha no meio → nada fica para trás em `~/.config/omarchy/themes` (teste na Task 3).
4. Limpeza com a pasta ativa sendo antiga, ou com pastas sem `.atelier-owned.json` → a ativa e as do usuário ficam (teste na Task 5).
5. Trocar de aba/ordem rápido no Workshop → respostas antigas descartadas por `requestId` (teste na Task 6).

---

### Task 1: Cliente do Workshop

**Files:**
- Create: `atelier/workshop.py`
- Test: `tests/core/test_workshop.py`

**Interfaces:**
- Produces:
  - `class WorkshopError(AtelierError)` com atributo `code: str` (`'nokey'` ou `'error'`).
  - `load_key(paths) -> str` — lê `paths.home/'.config/atelier/steam-api-key'`, `strip()`; ausente/vazia → `WorkshopError('sem chave da steam.', code='nokey')`.
  - `query(key, *, sort='populares', kind='todos', text='', cursor='*', opener=None, timeout=10) -> dict` com `{'items': list[dict], 'cursor': str|None, 'total': int}`; `sort` em `populares|recentes|votados`, `kind` em `todos|cenas|videos`.
  - Item: `{'id': 'ws:<n>', 'wid': '<n>', 'name': str, 'kind': 'cena'|'vídeo', 'thumb': str, 'res': str, 'size': int, 'subs': int, 'tags': list[str]}`.

- [ ] **Step 1: Write the failing tests** (opener falso que grava a `Request` e devolve um corpo JSON; padrão de `tests/core/test_explore.py`)
  - `test_params_by_sort`: `populares` → `query_type=3` e `days=30`; `recentes` → `query_type=1`; `votados` → `query_type=0`; `text='forest'` → `query_type=12` e `search_text=forest`; texto de 150 caracteres é cortado em 100. Sempre `appid=431960`, `numperpage=24`, `return_tags=true`, `cursor=*`, `match_all_tags=true`, `requiredtags[0]=Everyone`.
  - `test_params_by_kind`: `cenas` → `requiredtags[1]=Scene`; `videos` → `requiredtags[1]=Video`; `todos` → `excludedtags[0]=Web` e `excludedtags[1]=Application` e nenhum `requiredtags[1]`.
  - `test_cleans_items`: de uma resposta com 6 itens fica só o válido; descartados: `result=2`, `banned=true`, `publishedfileid='12a'`, `preview_url` em `http://` ou em outro host, sem tag `Everyone`, sem `Scene`/`Video`. O válido sai com `id='ws:3852216821'`, `kind='cena'`, `res='3840x2160'`, `size=23839505`, `subs=25`, `tags=['game']` (tags restantes em minúsculo, sem tipo/idade/`Wallpaper`/resolução, até 8, cada uma até 40), `name` cortado em 160.
  - `test_cursor_and_total`: `next_cursor` igual ao cursor enviado ou ausente → `cursor=None`; `total` vira int.
  - `test_errors_are_fixed_and_keyless`: com chave `TESTKEY123`: HTTP 403 → `'a steam recusou a chave.'`; 429 → `'muitas buscas seguidas. espere alguns segundos.'`; `socket.timeout`/`TimeoutError` → `'a steam não respondeu a tempo.'`; `URLError` cuja mensagem contém a URL completa → `'não foi possível falar com a steam.'`; corpo > 2 MB → `'resposta grande demais.'`; JSON inválido → `'resposta inválida da steam.'`; `geturl()` em outro host → `'não foi possível falar com a steam.'`. Em todos: `code == 'error'` e `'TESTKEY123' not in str(exc)` e `'key=' not in str(exc)`, e `exc.__cause__ is None` e `exc.__context__` suprimido (`raise ... from None`).
  - `test_load_key`: arquivo ausente e arquivo só com espaços → `code == 'nokey'`; arquivo `"abc\n"` → `'abc'`.

- [ ] **Step 2: Run** `python -m unittest tests.core.test_workshop -v` — Expected: FAIL (`ModuleNotFoundError: atelier.workshop`).

- [ ] **Step 3: Implement `atelier/workshop.py`** — URL `https://api.steampowered.com/IPublishedFileService/QueryFiles/v1/` montada com `urlencode`; `Request` com `User-Agent: Atelier`; ler no máximo 2 MB + 1 byte; todo erro relançado com `from None`.

- [ ] **Step 4: Run** the same command — Expected: all PASS.

- [ ] **Step 5: Commit** `git add atelier/workshop.py tests/core/test_workshop.py && git commit -m "feat(explorar): cliente do workshop da steam"` (com a linha Co-Authored-By).

### Task 2: Ações silenciosas e remoção do Workshop no serviço

**Files:**
- Modify: `atelier/service.py` (`Service.dispatch`), `atelier/qt.py` (`Backend`), `atelier/core.py` (nova `Library.remove_user_theme`)
- Test: `tests/core/test_services.py`, `tests/qt/test_runtime.py`

**Interfaces:**
- Produces:
  - `Service.dispatch('rescan', {})` → zera `library._catalog`, compara o conjunto de ids de `library.wallpapers()` antes/depois, chama `_reindex_later()` só se mudou; **não** chama `diagnostics`; devolve `snapshot()`.
  - `Service.dispatch('workshopRemovable', {'id': 'workshop:<n>'})` → `{'ok': True}`; item inexistente → `AtelierError('Wallpaper não encontrado. Atualize a biblioteca.')`; item não-Workshop → `AtelierError('Só itens do Workshop.')`; aplicado (algum caminho de `monitors.json` `monitors`/`base` ou `current/background` resolvido fica dentro de `item['project']`, ou é igual a `item['path']`) → `AtelierError('O wallpaper está aplicado. Troque-o antes de remover.')`.
  - `Service.dispatch('removeUserTheme', {'id': <nome>})` → `library.remove_user_theme(nome)` e snapshot.
  - `Library.remove_user_theme(name)`: só pastas diretas de `paths.user` com `colors.toml`, sem `.atelier-owned.json`, nome fora de `RESERVED`, que não seja `current/theme.name` nem `store.load().get('activeSourceTheme')` → move para `paths.data/'trash'/('theme-'+uuid4().hex)` (`shutil.move`). Recusas: `AtelierError('Tema protegido.')` ou `AtelierError('O tema está em uso. Troque-o antes de remover.')`.
  - `Backend.quiet(action: str, payload: str, token: int)` (Slot) → mesma fila (`self.pool`), sem mexer em `_busy`/`_pending` nem emitir `message`; se o resultado tem `'wallpapers'`, atualiza `_snapshot` (mesmo registro de imagens de `_finish`) e emite `changed`; sempre emite `replied(token, result_ou_None, error_str)`.
  - Sinal `Backend.replied = Signal(int, object, str)`.

- [ ] **Step 1: Write the failing tests** em `tests/core/test_services.py`:
  - `test_rescan_skips_diagnostics_and_reindexes_only_on_change`: `patch('atelier.service.diagnostics')` não é chamado; com `_reindex_later` mockado, 1ª chamada após criar uma pasta Workshop falsa (`steamapps/workshop/content/431960/<n>/project.json` + `preview.jpg`, como os testes existentes de `workshop_items`) → chamado 1 vez; 2ª sem mudança → continua 1.
  - `test_workshop_removable`: livre → `{'ok': True}`; com `monitors.json` apontando para um arquivo dentro do projeto → erro "aplicado"; id inexistente e id `image:…` → os erros acima.
  - `test_remove_user_theme`: tema instalado vai para `trash/theme-*`; `default`, pasta com `.atelier-owned.json`, e o tema em `theme.name` → recusados, pastas intactas.
- [ ] **Step 2:** em `tests/qt/test_runtime.py`, `test_quiet_does_not_toast_or_busy`: `backend.quiet('rescan','{}',7)` → `replied` recebe `(7, <dict>, '')`, nenhum `message` emitido, `busy` falso o tempo todo; `quiet('workshopRemovable','{"id":"x"}',8)` → `replied(8, None, <erro>)`.
- [ ] **Step 3: Run** `python -m unittest tests.core.test_services -v` e `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests/qt -v` — Expected: os novos FAIL.
- [ ] **Step 4: Implement** as three dispatch branches, `Library.remove_user_theme`, `Backend.quiet`/`replied`.
- [ ] **Step 5: Run** as suítes core e qt inteiras — Expected: PASS.
- [ ] **Step 6: Commit** `feat(serviço): rescan silencioso, remoção do workshop e de temas instalados`.

### Task 3: Temas da página do Omarchy

**Files:**
- Create: `atelier/omarchy_themes.py`
- Test: `tests/core/test_omarchy_themes.py`

**Interfaces:**
- Produces:
  - `parse_page(html: str) -> list[dict]` com itens `{'id': 'th:<pasta>', 'folder': str, 'name': str, 'repo': str, 'thumb': str}`; sem nenhum card válido → `ThemeListError('não foi possível ler a lista de temas.')` (`ThemeListError(AtelierError)`).
  - `folder_name(repo: str) -> str|None` — regra do `omarchy-theme-install`: basename sem `.git`, sem prefixo `omarchy-` e sufixo `-theme`, minúsculo; precisa casar `^[a-z0-9_][a-z0-9._+-]*$` (ASCII), senão `None`.
  - `list_themes(paths, *, refresh=False, opener=None, now=time.time) -> list[dict]` — cache `paths.home/'.cache/atelier/omarchy-themes.json'` (`{'fetched': float, 'items': [...]}`) válido por 24 h (86400 s); falha de rede ou de leitura com cache existente → devolve o cache (mesmo vencido); sem cache → relança o erro fixo.
  - `installed(paths, folder) -> bool` — existe `paths.user/folder` ou `paths.stock/folder`.
  - `install_theme(paths, repo, *, runner=run) -> str` (devolve a pasta).
- Página: `https://omarchy.org/themes/`. Card: `<li><a href="<repo>" …><img src="/assets/themes/<slug>.webp" …><span …>Nome</span></a></li>`. Repo casa `^https://github\.com/[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$`; imagem casa `^/assets/themes/[a-z0-9._-]{1,80}\.webp$` e vira `https://omarchy.org/assets/themes/<slug>.webp`; nome com `html.unescape`, `strip`, cortado em 60; repos duplicados: fica o primeiro; card com `folder_name` `None` é descartado.
- `install_theme`: repo precisa casar o regex acima e ter `folder_name`; pasta de destino já existe → `AtelierError('esse tema já está instalado.')`; `runner(['omarchy-git-url-check', repo])`; `runner(['git','clone','--depth','1','--',repo,str(temp)], timeout=120)` com `temp = paths.user/('.atelier-install-'+uuid4().hex[:8])`; `temp/'colors.toml'` precisa existir e ter `background`, `foreground` e `accent` em `#rrggbb` (ler com `tomllib`; erro de leitura conta como inválido), senão `AtelierError('esse repositório não é um tema do omarchy.')`; `temp.rename(paths.user/folder)`; em qualquer falha `shutil.rmtree(temp, ignore_errors=True)` antes de relançar. Erros do runner viram `AtelierError('não foi possível baixar o tema.')`.

- [ ] **Step 1: Write the failing tests** com um HTML de fixture escrito no teste (3 cards válidos — um com `&amp;` no nome — 1 duplicado, 1 com repo em `gitlab.com`, 1 com imagem `.png`, 1 com repo `https://github.com/x/..`):
  - `test_parse_page`: 3 itens, ordem da página, `thumb` absoluto, nome decodificado; `id` = `'th:'+folder`.
  - `test_parse_page_no_cards_raises`: `'<html></html>'` → `ThemeListError`.
  - `test_folder_name`: `https://github.com/gaius-codius/omarchy-batroun-theme` → `batroun`; `https://github.com/JJDizz1L/aetheria` → `aetheria`; `https://github.com/a/omarchy-Foo-Theme.git` → `foo`; `https://github.com/a/-x` → `None`.
  - `test_list_themes_cache`: 1ª chamada busca (opener conta 1), 2ª dentro de 24 h não busca, com `now` + 86401 busca de novo; opener falhando com cache vencido → devolve o cache; sem cache e opener falhando → `'não foi possível falar com o omarchy.org.'`.
  - `test_install_theme`: runner falso que cria `temp/colors.toml` válido → pasta final existe e nenhuma `.atelier-install-*` sobra; runner que cria clone sem `colors.toml` → erro "não é um tema" e nada sobra; `git` falhando → "não foi possível baixar o tema." e nada sobra; pasta já existente → erro "já está instalado" e o runner não é chamado; argv do clone exatamente `['git','clone','--depth','1','--',repo,<temp>]`.
- [ ] **Step 2: Run** `python -m unittest tests.core.test_omarchy_themes -v` — Expected: FAIL (módulo ausente).
- [ ] **Step 3: Implement** `atelier/omarchy_themes.py` (rede com as mesmas regras do Workshop: HTTPS, host conferido após redirecionamento, 10 s, 2 MB, erros fixos `from None`; parsing por regex sobre cada `<li>…</li>`).
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(explorar): lista e instalação de temas do omarchy.org`.

### Task 4: Ponte `Explorer` para a interface

**Files:**
- Modify: `atelier/qt.py`, `main.py` (registrar `atelierExplorer` só quando não é `--demo`)
- Test: `tests/qt/test_runtime.py`

**Interfaces:**
- Consumes: `workshop.load_key/query/WorkshopError` (Task 1), `omarchy_themes.list_themes/installed/install_theme` (Task 3).
- Produces: `class Explorer(QObject)` com `ThreadPoolExecutor(max_workers=1, thread_name_prefix='atelier-explorar')`, `close()`, e:
  - Slot `searchWorkshop(requestId: int, sort: str, kind: str, text: str, cursor: str)` → sinal `workshopResults(int requestId, list items, str cursor, int total, str code, str error)` (`cursor` `''` quando não há próxima página; `code` em `''|'nokey'|'error'`).
  - Slot `loadThemes(requestId: int, refresh: bool)` → sinal `themeResults(int requestId, list items, str error)`; cada item ganha `installed: bool`.
  - Slot `installTheme(repo: str)` → sinal `themeInstalled(str repo, str folder, str error)`.
  - Exceções inesperadas: registradas em `atelier.log` só com `type(exc).__name__` (sem traceback, para não vazar a URL) e devolvidas como `'algo deu errado. tente de novo.'`.
- `main.py`: `explorer=Explorer(paths)`; `setContextProperty('atelierExplorer', explorer)`; `app.aboutToQuit.connect(explorer.close)`. No modo demo, `atelierExplorer` = `None` (a interface mostra o painel de demonstração).

- [ ] **Step 1: Write the failing tests** em `tests/qt/test_runtime.py`, com `patch` em `atelier.workshop.query`/`load_key` e `atelier.omarchy_themes.list_themes`/`install_theme`:
  - `test_explorer_workshop_signal`: emite `(5, [item], '', 7, '', '')`; com `load_key` levantando `WorkshopError(code='nokey')` → `code == 'nokey'`; com `query` levantando `RuntimeError('https://…key=TESTKEY123')` → `error == 'algo deu errado. tente de novo.'` e `atelier.log` não contém `TESTKEY123`.
  - `test_explorer_themes_and_install`: `themeResults` com `installed` calculado; `themeInstalled(repo, 'batroun', '')`.
- [ ] **Step 2: Run** `QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests/qt -v` — Expected: FAIL.
- [ ] **Step 3: Implement** `Explorer` e o registro em `main.py`.
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(explorar): ponte Explorer com fila própria`.

### Task 5: Cópias de tema — galeria por conteúdo e limpeza

**Files:**
- Modify: `atelier/core.py` (`Desktop.apply_theme`, trecho de `atelier-applied-`; nova função `prune_applied`)
- Test: `tests/core/test_services.py` (ou novo `tests/core/test_applied_themes.py`)

**Interfaces:**
- Produces:
  - `gallery_link(src: Path, dst: Path, store: Path) -> None` — calcula sha256 de `src`, garante `store/(<sha256><sufixo minúsculo>)` (cópia atômica se não existir), e faz `os.link(store_file, dst)`; se o link falhar, `shutil.copy2(src, dst)`. `store = paths.data/'gallery'`. Usada como `copy_function` do `copytree` no lugar de `link_or_copy`.
  - `prune_applied(paths, keep_names: set[str], keep_recent=3, dry_run=False) -> list[str]` — com `dry_run=True` só devolve a lista, sem apagar nada; candidatos: pastas diretas `paths.user/'atelier-applied-*'` que tenham `.atelier-owned.json`; mantém `keep_names`, o conteúdo de `current/theme.name` e as `keep_recent` mais novas por `mtime` da pasta; apaga o resto com `shutil.rmtree`; depois apaga de `paths.data/'gallery'` os arquivos com `st_nlink == 1`; devolve os nomes apagados.
  - `apply_theme`: depois do `omarchy theme set` e da conferência do `default`, chama `prune_applied(self.p, {target})` dentro de `try/except Exception`, registrando falha em `paths.data/'atelier.log'` sem derrubar a aplicação.

- [ ] **Step 1: Write the failing tests:**
  - `test_gallery_shares_inodes`: duas pastas criadas com `copytree(..., copy_function=lambda s,d: gallery_link(s,d,store))` da mesma galeria → `os.stat(a/'x.jpg').st_ino == os.stat(b/'x.jpg').st_ino`; conteúdo igual ao original.
  - `test_prune_keeps_active_recent_and_foreign`: 8 pastas `atelier-applied-*` com `.atelier-owned.json` e mtimes crescentes, 1 `atelier-applied-zzz` sem o marcador, 1 tema `batroun`; `theme.name` = a mais antiga; `keep_names={'atelier-applied-nova'}` → sobram a mais antiga (ativa), `atelier-applied-nova`, as 3 mais recentes, a sem marcador e `batroun`; galeria sem links extras é esvaziada.
  - `test_prune_dry_run_deletes_nothing`: mesmo cenário com `dry_run=True` → devolve os mesmos nomes e todas as pastas continuam lá.
  - `test_apply_theme_survives_prune_failure`: `patch('atelier.core.prune_applied', side_effect=OSError)` → `apply_theme` termina sem erro e `atelier.log` tem a linha.
- [ ] **Step 2: Run** `python -m unittest discover -s tests/core -v` — Expected: os novos FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** a suíte core inteira — Expected: PASS.
- [ ] **Step 5: Commit** `fix(temas): galeria por conteúdo e limpeza das cópias aplicadas`.

### Task 6: Aba Workshop no Explorar e "remover…" na biblioteca

**Files:**
- Create: `ui/front/pending.js` (lógica pura do conjunto pendente), `ui/front/WorkshopView.qml`
- Modify: `ui/front/ExplorePage.qml` (aba `workshop` passa a usar `WorkshopView`), `ui/front/LibraryPage.qml` (menu + diálogo), `ui/LiveSession.qml` (`rescan`, `workshopRemovable` via `atelierBackend.quiet`), `ui/DemoSession.qml` (stubs sem efeito)
- Test: `tests/ui/tst_pending.qml`, `tests/ui/tst_front.qml` (se já carrega a página Explorar)

**Interfaces:**
- Consumes: `atelierExplorer.searchWorkshop/workshopResults` (Task 4); `atelierBackend.quiet/replied`, ações `rescan`/`workshopRemovable` (Task 2).
- Produces (`pending.js`, funções puras; `pending` é um objeto `{<wid>: {kind: 'install'|'remove', since: <ms>}}`):
  - `add(pending, wid, kind, now) -> novo objeto`
  - `settle(pending, installedWids /* objeto set */, now, windowMs) -> {pending, expired: [wid]}` — remove os resolvidos (install presente, remove ausente) e move para `expired` os com `now - since > windowMs`.
  - `WINDOW_MS = 15 * 60 * 1000`, `TICK_MS = 10000`.
- `LiveSession`: `function rescan(onDone)`, `function workshopRemovable(id, onDone)`; usam um contador de token e um mapa de callbacks ligados a `atelierBackend.replied`.

- [ ] **Step 1: Write the failing test** `tests/ui/tst_pending.qml` (`import "../../ui/front/pending.js" as P`):
  - `test_install_resolves_when_present`: add `'1'` install em t=0; `settle(p, {'1':true}, 1000, P.WINDOW_MS)` → pending vazio, expired `[]`.
  - `test_remove_resolves_when_absent`: add `'2'` remove; `settle(p, {}, 1000, …)` → vazio.
  - `test_expires_after_window`: add `'3'` install em t=0; `settle(p, {}, P.WINDOW_MS + 1, …)` → pending vazio, expired `['3']`; em `P.WINDOW_MS - 1` continua pendente.
  - `test_add_does_not_mutate`: o objeto original não muda.
- [ ] **Step 2: Run** `QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qmltestrunner -input tests/ui/tst_pending.qml` — Expected: FAIL (arquivo ausente).
- [ ] **Step 3: Implement `pending.js`**, rode de novo — PASS.
- [ ] **Step 4: Implement `WorkshopView.qml`** seguindo o design (seção 3) e o padrão visual/rolagem da grade Wallhaven de `ExplorePage.qml`:
  - linha de filtros `populares recentes votados // todos cenas vídeos` + campo `buscar no workshop` (`/` foca, `Esc` fecha detalhes); padrão `populares`/`todos`;
  - `requestId` incrementado a cada busca; `workshopResults` com id antigo é ignorado; próxima página pelo `cursor` ao chegar no fim; rodapé com os mesmos textos do Wallhaven ("24 por página, as próximas carregam ao chegar no fim", "fim dos resultados.", "nada encontrado.", erro em rosa);
  - badge esquerdo `▶ cena`/`▶ vídeo`, direito `✓ instalado` (id `'workshop:'+wid` em `session.wallpapers`), ou `aguardando a steam` se pendente, ou `a steam ainda não terminou` se expirado;
  - detalhes: `Image` (`sourceSize` limitado, `asynchronous`, `cache: false`), título, `<tipo> / <res> / <MB com 1 casa> MB / <subs> inscritos`, tags; botão `INSTALAR NA STEAM` (abre `steam://url/CommunityFilePage/<wid>`, `pending.add(...,'install')`, mostra "inscreva-se na steam; o item aparece aqui quando o download terminar.") ou `APLICAR` (`session.applyWallpaper` no `workshop:<wid>` com o monitor escolhido, como os detalhes do Wallhaven fazem com `setMonitor`) + link "abrir na steam"; expirado mostra o link "conferir de novo" (faz `rescan` e reinicia a janela);
  - `code === 'nokey'`: painel no lugar da grade com o texto "a busca no workshop usa a sua chave da steam em ~/.config/atelier/steam-api-key." e os links "criar uma chave" (`https://steamcommunity.com/dev/apikey`) e "abrir o workshop na steam" (o link atual);
  - `atelierExplorer` nulo (demo): o painel de demonstração atual;
  - timer `TICK_MS` ativo só com pendentes: chama `session.rescan` e `settle`; também `rescan` quando `Qt.application.state` vira `Qt.ApplicationActive` com pendentes.
- [ ] **Step 5: Modify `LibraryPage.qml`:** para `origin === 'Workshop'` o menu tem "abrir na steam" e "remover…"; "remover…" chama `session.workshopRemovable(id, cb)`; erro → `app.tell(erro)`; ok → `PixelDialog` título `remover`, mensagem `Para remover "<nome>", cancele a inscrição na página da Steam que vai abrir. A Steam apaga os arquivos e o item some daqui.`, botão `ABRIR NA STEAM`; confirmar abre `steam://url/CommunityFilePage/<n>` e registra o pendente de remoção num `pending` compartilhado (propriedade em `Front.qml`, passada para as páginas), para o mesmo timer resolver.
- [ ] **Step 6: Run** a suíte QML inteira e abra o app em modo demo e live para conferir que carrega: `QT_QPA_PLATFORM=offscreen /usr/lib/qt6/bin/qmltestrunner -input tests/ui` — Expected: tudo PASS; `python main.py --demo` sem erros de QML no console (feche após abrir).
- [ ] **Step 7: Commit** `feat(explorar): aba workshop e remoção pelo app`.

### Task 7: Aba temas no Explorar e remover tema instalado

**Files:**
- Create: `ui/front/ThemesView.qml`, `ui/front/themefilter.js`
- Modify: `ui/front/ExplorePage.qml` (terceira fonte `temas`), `ui/front/ThemesPage.qml` (menu), `ui/LiveSession.qml` (`removeUserTheme`), `ui/DemoSession.qml`
- Test: `tests/ui/tst_themefilter.qml`

**Interfaces:**
- Consumes: `atelierExplorer.loadThemes/themeResults/installTheme/themeInstalled` (Task 4); ação `removeUserTheme` (Task 2); `session.rescan` (Task 6); `session.setTheme(id)` (existente).

- [ ] **Step 1: Write the failing test** de filtragem: crie `ui/front/themefilter.js` com `filterThemes(items, query)` (casefold, `trim`, procura no `name` e no `folder`) e teste em `tests/ui/tst_themefilter.qml`: `'BAT '` acha `batroun`; `''` devolve tudo na mesma ordem.
- [ ] **Step 2: Run** qmltestrunner no arquivo — FAIL; implemente `themefilter.js` — PASS.
- [ ] **Step 3: Implement `ThemesView.qml`** (design, seção 6): carrega com `loadThemes(id, false)` na primeira vez que a aba fica ativa; link "atualizar lista" chama com `refresh=true`; grade com a captura (`PreserveAspectCrop`, `cache: false`) e o nome; badge `✓ instalado` (`installed` do item ou tema com `id === folder` em `session.themes`); busca `buscar tema` com `/`; detalhes com captura, nome, `github.com/<dono>/<repo>`, botão `INSTALAR` (chama `installTheme`, mostra "baixando o tema…", desabilita até `themeInstalled`; sucesso → `app.tell('tema instalado. aplique quando quiser.')` + `session.rescan`; erro → `app.tell(erro)`), ou `APLICAR` (`session.setTheme(folder)`, respeitando `app.canApply()`) e "abrir no github".
- [ ] **Step 4: Modify `ExplorePage.qml`:** fontes `wallhaven  workshop  temas`; o filtro de linha e a grade do Wallhaven só aparecem em `wallhaven`.
- [ ] **Step 5: Modify `ThemesPage.qml`:** temas com `origin === 'Personalizado'` e `protected` ganham "remover…" (desabilitado se `session.activeTheme === id`), com `PixelDialog` `Remover o tema "<nome>"? A pasta vai para a lixeira do Atelier.` e botão `REMOVER` → `session.removeUserTheme(id)`.
- [ ] **Step 6: Run** a suíte QML inteira e `python main.py --demo` — Expected: PASS e sem erros de QML.
- [ ] **Step 7: Commit** `feat(explorar): aba de temas e remoção de temas instalados`.

### Task 8: Validação no desktop

**Files:**
- Modify: `docs/VALIDATION.md` (nova seção "Explorar: workshop e temas — 2026-12-07")

- [ ] **Step 1:** rodar as três suítes (core, QML, Qt); todas verdes.
- [ ] **Step 2: Lista da primeira limpeza, sem apagar:** chamar `prune_applied(Paths(), set(), dry_run=True)` e registrar no relatório: quantas pastas seriam apagadas, quantas ficam, a ativa (`theme.name`) está entre as que ficam, nenhuma sem `.atelier-owned.json` na lista.
- [ ] **Step 3:** com o app real (`./run-atelier`), conferir:
  - Workshop: populares carregam com prévias; busca "forest"; filtro cenas/vídeos; `atelier.log` não contém a chave (`grep -c` com o valor lido do arquivo, sem imprimir o valor).
  - Temas: a lista carrega (~477); um tema não instalado instala sem ser aplicado (`theme.name` não muda); aparece na aba de temas; remover manda para a lixeira.
  - Aplicar um tema pelo app: `du -sh ~/.config/omarchy/themes` cai de ~4,9 GB para dezenas de MB; a ativa e as 3 mais recentes ficam.
- [ ] **Step 4:** itens que dependem do Pedro (inscrever-se na Steam, cancelar inscrição) vão para a lista de conferência dele no relatório final; não se inscrever em nada pela conta dele.
- [ ] **Step 5: Commit** `docs: validação do explorar (workshop e temas)`.
