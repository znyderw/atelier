# Atelier — Explorar: Workshop e temas, e limpeza das cópias de tema (design)

Data: 2026-12-07. Última parte do design aprovado em `2026-12-04-atelier-background-panel-design.md` (seção 5, "Explorar"). A parte do Wallhaven já existe (`ui/front/ExplorePage.qml`, `atelier/explore.py`).

## Intenção

O Pedro quer achar cenas e vídeos novos do Wallpaper Engine sem sair do Atelier e, quando cansar de um item do Workshop, conseguir tirar ele do PC pelo app. Hoje a aba "workshop" do Explorar só tem um link para a Steam, e o clique direito num item do Workshop na biblioteca só oferece "abrir na steam".

## Objetivos

1. Buscar no Workshop do Wallpaper Engine (app 431960) dentro da página Explorar, vendo só as prévias.
2. Instalar: o app abre a página do item na Steam; o Pedro se inscreve lá; quando a Steam termina de baixar, o card passa a mostrar "instalado" e o item aparece na biblioteca e no painel. **Decisão do Pedro: opção (a), sem aplicar sozinho.**
3. Remover um item do Workshop pelo app: o app confere se ele não está em uso, abre a página do item na Steam para o Pedro clicar em "Cancelar inscrição", e o item some da biblioteca quando a Steam apaga a pasta. **Decisão do Pedro: opção (1).**

4. **Temas no Explorar** (pedido do Pedro em 2026-12-07: "meio que seria o workshop só que de temas"): navegar pelos temas da página https://omarchy.org/themes/ dentro do Atelier, instalar e aplicar por lá, e remover temas instalados.
5. **Parar o acúmulo de cópias de tema** (aprovado pelo Pedro: limpeza automática e corrigir a origem). Em 2026-12-07 havia 328 pastas `atelier-applied-*` em `~/.config/omarchy/themes`, somando 4,9 GB, a mais antiga de 2026-10-30.

## Não-objetivos

- Inscrever, cancelar inscrição ou baixar itens sem a Steam (a chave da Web API só lê; apagar a pasta faz a Steam baixar de novo).
- Selo de peso ou estimativa no Explorar (na etapa 3 o Pedro ficou com peso só medido).
- Esconder itens no Atelier sem passar pela Steam (opção (2), recusada).
- Itens do tipo Web ou Application; itens que não sejam "Everyone".

## Anti-objetivos (falha mesmo funcionando)

- A chave da Steam aparecer em qualquer lugar fora de `~/.config/atelier/steam-api-key`: na interface QML, em mensagens de erro, em `atelier.log`, no repositório, em testes ou no cofre.
- Uma busca lenta da Steam travar a fila do app (aplicar wallpaper, favoritar) ou a interface.
- O app trocar o wallpaper sozinho depois de uma inscrição.
- Remover (abrir o cancelamento) um item que está aplicado em algum monitor.

## Restrições

- Python/PySide6/QML, padrão do repositório. Sem dependências novas (urllib da stdlib, como `explore.py`).
- Limites da seção 5: HTTPS fixo em `api.steampowered.com`, timeout de 10 s, resposta de até 2 MB, strings truncadas, ids validados.
- Miniaturas carregadas da URL e mantidas só em memória (sem cache em disco).
- Vídeos e cenas instalados seguem as regras já vigentes do supervisor (linux-wallpaperengine, sem áudio, desliga coberto). Nada muda no motor.
- Texto da interface em pt-BR, minúsculo, no estilo da página Explorar atual.

## Abordagens

| Abordagem | Como | Troca |
|---|---|---|
| **A. Busca em Python numa fila própria (escolhida)** | `atelier/workshop.py` faz a chamada; um executor de uma thread, separado da fila do app, devolve resultados já limpos para o QML por sinal | A chave nunca sai do Python; a busca não bloqueia aplicar/favoritar |
| B. XHR no QML, como o Wallhaven | O QML monta a URL com a chave | Expõe a chave à camada de interface e ao QML; descartada |
| C. Busca pela fila única atual (`Backend.dispatch`) | Reaproveita a fila | Uma busca de até 10 s atrasa aplicar wallpaper; descartada |

Só A atende os anti-objetivos; não houve escolha a fazer com o Pedro além disso.

## Design

### 1. Cliente da API (`atelier/workshop.py`)

- `query(key, *, sort, kind, text, cursor, opener=None, timeout=10) -> {'items': [...], 'cursor': str|None, 'total': int}`.
- Endpoint: `GET https://api.steampowered.com/IPublishedFileService/QueryFiles/v1/` com `appid=431960`, `numperpage=24`, `cursor` (`*` na primeira página, depois o `next_cursor`), `return_tags=true`, `return_vote_data=false`, `requiredtags` contendo `Everyone` e, se houver filtro de tipo, `Scene` ou `Video`, com `match_all_tags=true`; sem filtro de tipo, `excludedtags` = `Web`, `Application`.
- Ordenação (`sort`):
  - `populares`: `query_type=3` (tendência) com `days=30`;
  - `recentes`: `query_type=1` (data de publicação);
  - `votados`: `query_type=0` (mais votados);
  - com `text` não vazio: `query_type=12` (busca por texto) e `search_text` (até 100 caracteres).
- Verificado em 2026-12-07 com a chave do Pedro: a resposta traz `publishedfileid`, `title`, `preview_url` (em `https://images.steamusercontent.com/ugc/...`), `file_size`, `subscriptions`, `tags` (inclui resolução como `3840 x 2160` e `Everyone`), `result`, além de `total` e `next_cursor`.
- Limpeza de cada item (descartar o item se falhar):
  - `result == 1`, não `banned`;
  - `publishedfileid` só dígitos, até 20;
  - `preview_url` HTTPS com host `images.steamusercontent.com`;
  - tags precisam conter `Everyone` e `Scene` ou `Video` (o tipo sai daí: `cena`/`vídeo`);
  - `title` truncado em 160, `file_size` e `subscriptions` inteiros ≥ 0;
  - resolução: a tag no formato `N x M`, se houver;
  - tags restantes (sem tipo, idade, `Wallpaper` e resolução), no máximo 8, cada uma truncada em 40.
- Saída por item: `{'id': 'ws:<n>', 'wid': '<n>', 'name', 'kind', 'thumb', 'res', 'size', 'subs', 'tags'}`.
- Segurança da chave:
  - lida de `~/.config/atelier/steam-api-key` por `load_key(paths)`; ausente/vazia → erro "sem chave" tratado na interface (seção 3);
  - a URL final é conferida (`https`, host `api.steampowered.com`); resposta maior que 2 MB, não JSON ou status ≠ 200 viram mensagens fixas em pt-BR;
  - **nenhuma mensagem de erro inclui texto de exceção, URL ou corpo da resposta**; o que vai para `atelier.log` também não (só o tipo do erro). 403 vira "a steam recusou a chave."; 429 "muitas buscas seguidas. espere alguns segundos."; timeout "a steam não respondeu a tempo.".

### 2. Ponte Qt

- Um objeto novo no `atelier/qt.py` (ex.: `Workshop(QObject)`), registrado no contexto como `atelierWorkshop`, com executor próprio de **uma** thread.
- `search(requestId: int, sort, kind, text, cursor)` (Slot) → roda `workshop.query` no executor → sinal `results(requestId, items, cursor, total, error)`. O QML descarta respostas de `requestId` antigo (mesmo padrão do Wallhaven).
- `DemoSession`/modo sem desktop: a aba mostra o painel de demonstração atual; nenhuma chamada de rede.

### 3. Aba Workshop no Explorar (`ui/front/ExplorePage.qml`)

```
│ wallhaven  workshop  //  populares  recentes  votados  //  todos cenas vídeos   [buscar no workshop] │
│ ┌──────────┐ ┌──────────┐ ┌──────────┐                          ┌ workshop ─────────────┐          │
│ │ prévia   │ │          │ │ ✓ instal.│                          │ [prévia]              │          │
│ │ ▶ cena   │ │ ▶ vídeo  │ │          │                          │ Witcher IV Forest     │          │
│ └──────────┘ └──────────┘ └──────────┘                          │ cena / 3840x2160 /    │          │
│ 24 por página, as próximas carregam ao chegar no fim            │ 23 MB / 25 inscritos  │          │
│                                                                 │ tags: game            │          │
│                                                                 │ [INSTALAR NA STEAM]   │          │
│                                                                 └───────────────────────┘          │
```

- Mesma grade (`CardGrid`), mesma rolagem infinita, mesmo rodapé e mesmo painel de detalhes do Wallhaven; o acento continua ciano.
- Badge esquerdo: `▶ cena` / `▶ vídeo`; badge direito: `✓ instalado` quando `workshop:<n>` está em `session.wallpapers`.
- Prévias: `Image` com `sourceSize` do card, `asynchronous`, sem cache em disco (só a memória do Qt). Prévias GIF mostram o primeiro quadro.
- Detalhes: prévia, título, `tipo / resolução / tamanho em MB / N inscritos`, tags, e:
  - não instalado: botão **INSTALAR NA STEAM** → `Qt.openUrlExternally('steam://url/CommunityFilePage/<n>')`, marca o id como "aguardando a steam" e mostra a linha "inscreva-se na steam; o item aparece aqui quando o download terminar.";
  - instalado: botão **APLICAR** (aplica `workshop:<n>` no monitor escolhido pelo caminho já existente, `session.applyWallpaper`) e link "abrir na steam".
- Sem chave: painel no lugar da grade explicando que a busca usa a chave em `~/.config/atelier/steam-api-key` e um link "criar uma chave" (`https://steamcommunity.com/dev/apikey`), mais o link atual "abrir o workshop na steam".
- Teclas iguais às do Wallhaven: `/` foca a busca, `Esc` fecha os detalhes.

### 4. Detectar instalação e remoção

- Uma ação nova e leve no serviço, `rescan`: zera o catálogo (`library._catalog=None`), dispara `_reindex_later()` e devolve o snapshot. Não roda `diagnostics`.
- O QML guarda um conjunto `pending` de ids do Workshop aguardando a Steam (instalação ou remoção).
- Enquanto `pending` não estiver vazio: `rescan` quando a janela do app volta a ficar ativa e, além disso, a cada 10 s, por no máximo 15 minutos desde a última ação. Um id sai de `pending` quando o estado esperado aparece (presente para instalação, ausente para remoção).
- Sem nada pendente, nada é verificado.

### 5. Remover um item do Workshop

- Clique direito num item do Workshop na biblioteca (`LibraryPage.qml`): "abrir na steam" continua e entra "remover…".
- "remover…" chama a ação nova do serviço `workshopRemovable` (`id`): confere que o item existe e que nenhum monitor está com ele aplicado (mesma checagem de `Library.remove`: `monitors.json` e `current/background`, comparando pelo caminho da pasta do projeto). Em uso → erro "O wallpaper está aplicado. Troque-o antes de remover.".
- Se puder: diálogo "Para remover "<nome>", cancele a inscrição na página da Steam que vai abrir. A Steam apaga os arquivos e o item some daqui." com botão **ABRIR NA STEAM**. Ao confirmar: abre `steam://url/CommunityFilePage/<n>` e coloca o id em `pending` (remoção).
- Pesos (`weights.json`) e recentes (`recent.json`) do item removido ficam como estão; o índice já ignora ids que não existem.

### 6. Temas no Explorar

- **Fonte:** a própria página https://omarchy.org/themes/ (HTML estático; em 2026-12-07 tinha 477 temas). Cada card é `<li><a href="<repo GitHub>"><img src="/assets/themes/<slug>.webp" …><span …>Nome</span></a></li>`. O `src/data/themes.json` do repositório `omacom/omarchy-site` tinha só 219 entradas, então **não** é a fonte; a lista tem que bater com a página.
- **Busca e cache:** Python (`atelier/omarchy_themes.py`), mesma fila própria do Workshop (`atelierWorkshop` vira o objeto do Explorar, ou um irmão dele). HTTPS fixo em `omarchy.org`, timeout de 10 s, resposta até 2 MB. A lista limpa fica em `~/.cache/atelier/omarchy-themes.json` por 24 h; "atualizar" força nova leitura. Sem rede e sem cache: mensagem fixa.
- **Validação por card (descartar se falhar):** repo casa `^https://github\.com/[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$`; imagem casa `^/assets/themes/[a-z0-9._-]{1,80}\.webp$` e vira `https://omarchy.org` + caminho; nome com entidades HTML decodificadas, truncado em 60.
- **Nome da pasta:** a mesma regra do `omarchy-theme-install`: basename do repo sem `.git`, sem prefixo `omarchy-` e sufixo `-theme`, minúsculo, e precisa casar `^[a-z0-9_][a-z0-9._+-]*$`. Instalado = existe `~/.config/omarchy/themes/<nome>` ou `/usr/share/omarchy/themes/<nome>`.
- **Aba:** terceira fonte no Explorar, `wallhaven  workshop  temas`. Grade com a captura (`PreserveAspectCrop`, só em memória), busca local pelo nome (`/`), badge `✓ instalado`. Detalhes: captura grande, nome, `github.com/<dono>/<repo>`, e:
  - não instalado: **INSTALAR**;
  - instalado: **APLICAR** (o caminho de tema que já existe, `session.setTheme(<nome>)`) e "abrir no github".
- **Instalar não aplica** (mesma linha da decisão (a) do Workshop). O `omarchy theme install` clona **e aplica** na hora, então o Atelier não usa ele: roda `omarchy-git-url-check <repo>`, `git clone --depth 1 -- <repo> <themes>/.atelier-install-<aleatório>` (timeout 120 s), exige `colors.toml` válido na raiz do clone (senão apaga o clone: "esse repositório não é um tema do Omarchy.") e renomeia para `<themes>/<nome>`. Se a pasta já existe, não sobrescreve. Depois, `rescan` para o tema aparecer na aba de temas.
- **Remover:** na aba de temas do app (`ThemesPage.qml`), temas instalados pelo usuário (pasta em `~/.config/omarchy/themes`, sem `.atelier-owned.json`, não `default`, não `wallpaper-auto`) ganham "remover…". Bloqueado se for o tema de origem ativo (`activeSourceTheme`/`theme.name`). A pasta vai para a lixeira recuperável do Atelier (`~/.local/share/atelier/trash/`), não para `rm -rf`.
- Temas são de terceiros; o Atelier só clona e lê `colors.toml`/`backgrounds`. Quem aplica continua sendo o `omarchy theme set`, que só copia os arquivos permitidos.

### 7. Cópias de tema aplicado (`atelier-applied-*`)

**Causa (verificada):** cada aplicação de tema ou paleta cria `~/.config/omarchy/themes/atelier-applied-<id>/` com `colors.toml` e a galeria de fundos copiada de `~/.local/state/omarchy/current/theme/backgrounds`. O código tenta `os.link`, mas o `omarchy theme set` copia o tema para `current/theme` a cada troca, então a galeria em `current` são sempre arquivos novos; o link funciona, mas na troca seguinte `current` é recriado e cada pasta fica com o seu próprio conjunto (todas com 1 link, ~15 MB cada). Nada apaga as pastas antigas.

- **Origem:** a galeria passa a ser guardada uma vez só, por conteúdo, em `~/.local/share/atelier/gallery/<sha256><ext>`; cada `atelier-applied-*/backgrounds/<nome>` é um hard link para lá (mesmo sistema de arquivos, btrfs; se o link falhar, copia como hoje). Assim N pastas com a mesma galeria ocupam o espaço de uma.
- **Limpeza automática:** depois de cada `apply_theme` bem-sucedido, apagar pastas `atelier-applied-*` que tenham `.atelier-owned.json` e **não** sejam: a que acabou de ser aplicada, a de `current/theme.name`, nem uma das 3 mais recentes. Depois, apagar do `gallery/` os arquivos com 1 link só. Falha na limpeza nunca derruba a aplicação (só vai para `atelier.log`).
- Nunca tocar em pastas sem `.atelier-owned.json` (temas do usuário ou do Omarchy).
- **Primeira limpeza** (as 328 de hoje): acontece sozinha na primeira aplicação depois da atualização. Na validação no desktop, antes dela, listar o que seria apagado e conferir.

## Esclarecimentos

Respostas às perguntas da checagem do construtor (todas decididas por mim; nenhuma mudava o que o Pedro pediu):

1. **Retorno de `rescan` e `workshopRemovable`.** Ficam na fila única do `Backend` (sem corrida com o catálogo e o reindex), por um caminho silencioso novo: `Backend.quiet(action, payload, token)` (Slot), que roda `Service.dispatch` na mesma fila, **não** mexe em `busy` nem emite `message`, atualiza o snapshot quando o resultado é um snapshot e emite `replied(token, result, error)`. `workshopRemovable` devolve `{'ok': true}` ou erro; o QML só abre o diálogo com `ok`.
2. **Pendente que nunca chega.** Depois de 15 min sem o estado esperado (instalação ou remoção), o id sai da verificação automática e o card/detalhes mostram "a steam ainda não terminou. conferir de novo"; clicar faz um `rescan` e reabre a janela de 15 min. `pending` vive só na memória do QML; perder no reinício é aceitável (abrir o app já relê a biblioteca). Itens que o `workshop_items` não lista (tipo fora de cena/vídeo, prévia que não é imagem, biblioteca Steam fora dos caminhos conhecidos) ficam fora do escopo e caem nesse mesmo aviso.
3. **Qual menu.** Só a interface nova (`ui/front/LibraryPage.qml`, com `PixelDialog`). A interface antiga (`ui/Main.qml`, `--classic`) não muda.
4. **Ids.** `ws:<n>` só identifica o card na grade do Explorar; o item da biblioteca é `'workshop:' + wid`. "instalado" = esse id existe em `session.wallpapers`, ignorando filtros da biblioteca. APLICAR passa pela validação já existente de `Desktop.apply_wallpaper` (inclui a checagem do projeto em `core.py`), sem mudança.
5. **`rescan`.** Ramo novo em `Service.dispatch`. Compara o conjunto de ids de wallpapers antes e depois de zerar o catálogo e só chama `_reindex_later()` se mudou.
6. **Desktop desativado (`desktopEnabled` falso).** A busca funciona e INSTALAR/abrir na Steam também; APLICAR segue `app.canApply()` como hoje. `DemoSession` não faz rede.
7. **Sem chave.** O sinal fica `results(requestId, items, cursor, total, code, error)`, com `code` em `''`, `'nokey'` ou `'error'`; o QML decide o painel "sem chave" por `code === 'nokey'`.

## Decisões que tomei (o Pedro pode reverter)

1. "populares" = tendência dos últimos 30 dias, para casar com o "toplist de 1 mês" do Wallhaven.
2. Só itens "Everyone", como o Wallhaven só SFW.
3. No lugar do selo de peso, resolução, tamanho e inscritos.
4. Verificação de instalação/remoção só enquanto há algo pendente (foco da janela + a cada 10 s, até 15 min).
5. Depois de instalado, o card oferece APLICAR, mas nada é aplicado sem clique.
6. Temas: a fonte é a página do site, não o `themes.json` do repositório (219 contra 477); cache de 24 h.
7. Temas: instalar só clona, sem aplicar; o Atelier clona por conta própria porque o `omarchy theme install` aplica na hora.
8. Temas: remover manda para a lixeira do Atelier em vez de apagar.
9. Cópias: mantém a ativa e as 3 mais recentes; galeria por conteúdo com hard links.

## O que fica para quem constrói

- Nomes internos, divisão do QML (pode extrair a aba Workshop para um componente), mensagens de erro além das fixadas acima.
- Como testar a ponte Qt (padrão de `tests/qt`).

## Critérios de aceite

- Testes de `workshop.query` com respostas falsas: parâmetros corretos por ordenação/tipo/texto, limpeza de itens inválidos, limite de 2 MB, timeout, 403/429, URL final fora do host, e **nenhuma mensagem de erro ou log contendo a chave**.
- Teste do serviço: `rescan` não chama `diagnostics`; `workshopRemovable` recusa item aplicado e item inexistente.
- Teste de QML para o conjunto `pending` e a marcação "instalado".
- Testes de temas: leitura da página com HTML falso (cards válidos e inválidos), regra do nome da pasta igual à do Omarchy, instalar com clone falso (sem `colors.toml` → nada fica para trás; pasta existente → não sobrescreve), remover bloqueado no tema ativo.
- Testes das cópias: N aplicações seguidas deixam só ativa + 3; pastas sem `.atelier-owned.json` intactas; arquivos de galeria iguais compartilham inode; falha na limpeza não falha a aplicação.
- No desktop (temas): instalar um tema da página sem que ele seja aplicado, aplicar pelo app, remover; e ver `~/.config/omarchy/themes` cair de 4,9 GB para alguns MB depois de uma aplicação.
- No desktop: buscar, abrir a Steam, inscrever-se num item, ver "instalado" sem reabrir o app, aplicar; cancelar a inscrição pelo fluxo "remover…" e ver o item sumir.
