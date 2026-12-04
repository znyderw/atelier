# Atelier: motor de fundo próprio, painel na barra e Explorar

Data: 2026-12-04. Decisões registradas no Brain (`projetos/atelier/DECISOES.md`, D-001 a D-009).

## Intenção

O Pedro gostou do painel do plugin Wallpaper Library: miniatura do wallpaper atual, busca, grade de categorias com capa e shuffle, aberto direto pela barra do Omarchy. Ele quer algo assim para o Atelier, usando a biblioteca que o Atelier já tem (imagens locais e o Workshop do Wallpaper Engine). Também quer que o fundo animado gaste o mínimo possível de hardware (i3-9100F, GTX 1650 de 4 GB, onde a VRAM é o gargalo nos jogos) e que o Atelier deixe de depender do plugin de terceiros per-monitor-background. Hoje esse plugin está editado à mão, e as atualizações apagam essas edições. Depois disso, quer navegar por wallpapers da internet (Wallhaven e Workshop da Steam) sem baixar nada até escolher.

O que ele disse que importa:
- "Se eu não estou vendo o fundo, não faço questão das animações."
- No segundo monitor o fundo fica "esquisito" quando há tela cheia no primeiro.
- Nenhum wallpaper com música.
- Ele raramente usa vídeo nos dois monitores ao mesmo tempo.
- Categorias pelas tags do Workshop, mas renomeáveis, e com coleções próprias se ele quiser.
- O visual é dele: o design "Atelier_front" (app 0.4.0) também define o painel da barra.

## Objetivos

1. **Fundo por monitor** (imagem, vídeo ou cena do Wallpaper Engine) desenhado por um plugin do próprio Atelier, sem o per-monitor-background.
2. **Animação só com o fundo visível**, decidida monitor por monitor:
   - cena coberta: o processo do linux-wallpaperengine é encerrado (libera a VRAM) e uma foto da cena fica no lugar;
   - fundo visível de novo: a cena volta a rodar.
3. **Tela cheia num monitor não congela o outro.**
4. **Zero áudio** em qualquer wallpaper.
5. **Painel na barra**: wallpaper atual, busca, categorias com capa, abrir categoria, aleatório (por categoria e geral) e teclado completo. Aplica no monitor onde o painel foi aberto.
6. **Categorias** automáticas (tags do Workshop e pastas locais), renomeáveis e ocultáveis, mais coleções criadas pelo usuário.
7. **Explorar** (fase final): Wallhaven e Workshop só com prévias. O arquivo completo só é baixado ao aplicar ou salvar.
8. **Aviso de peso**: cada cena e vídeo mostra se é Leve, Médio ou Pesado, com base em medição real de VRAM e CPU (estimativa até a primeira execução).

## Não-objetivos

- Renderizador próprio de cenas do Wallpaper Engine. O formato é fechado; as cenas continuam no linux-wallpaperengine (D-005).
- Wallpapers do tipo "Web" do Workshop.
- Dois vídeos diferentes ao mesmo tempo em monitores diferentes (D-008).
- Distribuição para outras pessoas. O projeto é pessoal e de portfólio.
- Conteúdo NSFW no Explorar.

## Anti-objetivos (falha mesmo que "funcione")

- Um laço que consulte o sistema periodicamente com o desktop parado. A política deve reagir a eventos e ficar em ~0% de CPU quando nada muda.
- Quebrar a troca de tema e de fundo do Omarchy (`omarchy-theme-set`, `omarchy-theme-bg-set` e a IPC `background`).
- Perder o fundo por monitor que o Pedro usa hoje.
- Quebrar os hooks do GameMode (`suspendEngine`/`resumeEngine`), que liberam VRAM durante os jogos.
- Deixar processos do linux-wallpaperengine órfãos ocupando a GPU.
- Mostrar no painel texto vindo de arquivos ou da rede como rich text (regra de segurança do guia de plugins do Omarchy).

## Restrições e fatos verificados

- **Shell:** o Omarchy roda bar, overlays e plugins num único processo Quickshell (`omarchy-shell`). Um plugin travado afeta a barra.
- **Fundo oficial:** o `omarchy.background` 1.0.0 desenha só imagens paradas e atende a IPC `background` (`refresh`, `set`, `setInstant`, `setSuspended`, `transition`, `themeTransition`, `prepare`). O vídeo fica com o **OWE**.
- **OWE** (`owe` 0.2.14, serviço `owed`): motor oficial do Omarchy para mp4, gif e imagens, via mpv.
  - Já pausa com tela cheia e com janela no workspace (a config do Pedro tem `occupied_workspace = true`) e fecha o renderer quando não há vídeo.
  - Recebe o arquivo por `owe set <path>`, que atualiza o symlink do fundo do Omarchy.
  - O renderer tem um comando `skip` com lista de `outputs` [hipótese: é o que permite tocar o vídeo num monitor só].
- **Customizar o fundo oficial:** o guia de plugins manda clonar (`omarchy plugin clone omarchy.background`). O clone é do usuário e sobrevive às atualizações.
- **Plugins com mais de um tipo** existem (o `menu` oficial tem `["menu","bar-widget"]`) [hipótese: `["service","bar-widget"]` também funciona].
- **Hyprland:** o socket de eventos (`.socket2.sock`) existe e fica em silêncio com o desktop parado (verificado: 0 eventos em 4 s).
- **linux-wallpaperengine:** tem `--screenshot <arquivo>` e `--screenshot-delay <frames>`, `--no-fullscreen-pause`, `--silent`, `--fps`, `--disable-particles` e `--hwdec`.
- **Workshop do Pedro:** 85 itens (70 cenas, 12 vídeos, 3 sem tipo), 2.5 GB, com tags.
- **Dados existentes:** o Atelier lê os monitores de `~/.local/state/omarchy/background-monitors.json` e mantém dados em `~/.local/share/atelier`.
- **Chave da Steam:** fica em `~/.config/atelier/steam-api-key` (modo 600). Nunca vai para log, repositório ou Brain.

## Abordagens consideradas

| | Abordagem | Prós | Contras |
|---|---|---|---|
| **A (escolhida)** | Plugin próprio do Atelier no Omarchy, clonado do fundo oficial, no lugar do per-monitor-background. Supervisiona as cenas e hospeda o painel. | Tira a dependência de terceiros; menor uso de hardware; integra com a IPC do Omarchy. | Roda dentro da shell; um erro pode afetar a barra. |
| B | Daemon externo com mpvpaper e hyprpaper, mais um plugin só para o painel. | Isolado da barra. | Troca uma dependência por três. |
| C | Manter o per-monitor-background e só ajustar flags e política. | Menos trabalho. | Mantém a dependência; as edições somem a cada atualização. |

Depois da escolha, os vídeos saíram do player Qt Multimedia previsto e foram para o **OWE** (D-008). Motivo: ele já existe, é oficial e otimizado, e assim nenhum vídeo roda dentro do processo da barra.

## Desenho

### 1. Plugin `atelier.background` (QML, dentro do Omarchy)

Clonado do `omarchy.background` atual, para herdar as transições e a IPC oficial sem reescrevê-las. Responsabilidades:

- **Fundo por monitor.** Lê e grava `background-monitors.json` (mesmo formato de hoje, para não perder o estado). Cada monitor mostra uma imagem, a foto de uma cena ou fica transparente quando o vídeo do OWE ou a cena ao vivo estão nele.
- **IPC `background` oficial** (`set`, `transition`, `themeTransition`, ...). O tema e o fundo do Omarchy continuam funcionando; `set` sem monitor vale para o monitor focado, como faz o per-monitor-background.
- **IPC do Atelier** preservada para não quebrar o app nem os hooks: `atelierCapabilities`, `atelierApply(screen, payload)`, `suspendEngine`, `resumeEngine`, `engineStatus`. Pode ganhar uma versão 2 se o payload precisar de campos novos; a v1 continua aceita até o Atelier migrar.
- **Vídeo:** entrega o arquivo ao OWE (`owe set`) e marca o monitor do vídeo como transparente. Os outros monitores continuam com o que tinham.
- **Cenas:** não roda processo nenhum diretamente. Pede ao supervisor (seção 2) para ligar ou desligar a cena de cada monitor e mostra a foto enquanto ela está desligada.

### 2. Supervisor de cenas (Python, um processo para todos os monitores)

Evolução do `engine_bridge.py` e do `playback_policy.py`, sem SIGSTOP:

- **Reage a eventos do Hyprland** via `.socket2.sock` (`openwindow`, `closewindow`, `movewindow`, `workspace`, `focusedmon`, `fullscreen`, `changefloatingmode`, `monitoradded/removed`). Depois de cada lote de eventos, espera ~300 ms e consulta `hyprctl -j monitors` e `clients` uma vez. Com o desktop parado não faz nada.
- **Regra por monitor:** "ocupado" usa a mesma definição de `occupied()` que já existe e tem testes.
  - Ocupado por mais de **N segundos** (proposta: 5 s, configurável): encerra o renderer daquele monitor, e a foto passa a aparecer.
  - Livre: religa o renderer com a foto embaixo, para não piscar.
  - Os N segundos evitam ligar e desligar ao trocar de janela rapidamente.
- **Comando do renderer:** o atual, mais `--no-fullscreen-pause`:
  ```
  linux-wallpaperengine --silent --no-fullscreen-pause --fps 30 --disable-mouse \
    --layer background --assets-dir <assets> --scaling fill --screen-root <monitor> --bg <projeto>
  ```
- **Foto da cena:** na primeira vez que uma cena roda, uma captura via `--screenshot` vai para `~/.cache/atelier/scene-stills/<id>.png`. Enquanto a captura não existe, usa o `preview` do projeto.
- **GameMode:** `suspendEngine` encerra todas as cenas (todas viram foto); `resumeEngine` devolve a decisão à regra normal. Os hooks atuais do `gamemode.ini` continuam iguais.
- **Robustez:** mantém o `PR_SET_PDEATHSIG`, a remoção de renderers órfãos e o lock por monitor que já existem em `playback_policy.py`.

### 3. Índice e categorias (Python, no Atelier)

- O Atelier gera `~/.cache/atelier/index.json` com os itens (id, nome, origem, tipo, caminho, tags, capa) e as categorias.
- O painel só lê esse arquivo; nenhum Python roda ao abrir o painel.
- O índice é regenerado quando a biblioteca muda (botão de atualizar, importação ou uma mudança detectada nas pastas).
- **Categorias:**
  - automáticas: tags do Workshop (`project.json` → `tags`) e nome da pasta dos wallpapers locais;
  - sobreposições do usuário, guardadas no store do Atelier: renomear, ocultar, mudar a capa;
  - coleções: nome mais uma lista de ids, montadas pelo usuário.
  - Um item pode estar em várias categorias.
- **Capas e miniaturas:**
  - imagens: `vipsthumbnail --smartcrop=attention` em 480x270, em paralelo (até `nproc`), com cache por conteúdo;
  - vídeos: um quadro via ffmpeg e depois a mesma etapa.
  - No app, a grade passa a usar `PreserveAspectCrop` (acaba com as faixas pretas). O ffmpeg fica só para vídeos.
- **Linha de comando:** `atelier-cli` com `apply <id> [--monitor M]`, `random [categoria] [--monitor M]`, `current`, `reindex`. O painel chama esses comandos ao aplicar.

### 4. Painel na barra

- Widget na barra do Omarchy (a barra da shell Quickshell, não a Waybar), no mesmo plugin se `["service","bar-widget"]` funcionar; senão, um plugin irmão `atelier.panel`.
- Usa `KeyboardPanel` e `PanelKeyCatcher` do Omarchy.
- **Funções:**
  - wallpaper atual no topo, busca e grade de categorias com capa e contagem;
  - abrir uma categoria e ver os itens dela;
  - aleatório: `r` dentro da categoria, `s` em toda a biblioteca;
  - teclado: setas/hjkl, Enter, `/` e Esc;
  - aplicar no monitor de onde o painel foi aberto, com troca por abas.
- O Wallpaper Library foi removido em 2026-12-04; ele servia só de referência de layout.
- Todo texto vindo do índice usa `textFormat: Text.PlainText`.

**Visual (D-006): o mesmo design do app Atelier 0.4.0, num painel de ~620x680 px.**

```
┌───────────────────────────────────────────────┐
│ ATELIER          DP-1  HDMI-A-1      ⤮ aleat. │  Silkscreen; abas de monitor
├───────────────────────────────────────────────┤
│ ┌─────────────┐  EM USO                       │
│ │  miniatura  │  Black Souls - Grimm Despair  │  rosa / sans 16
│ │    16:9     │  cena · leve · ■■■■ tema      │  mono, selo de peso
│ └─────────────┘                               │
│ buscar ____________________________________   │  linha sublinhada
│ categorias 12                                 │
│ ┌──────────┐ ┌──────────┐ ┌──────────┐        │
│ │ capa     │ │ capa     │ │ capa     │        │  cards 16:9 iguais,
│ │Game · 15 │ │Vehicle 14│ │Medieval11│        │  3 por linha
│ └──────────┘ └──────────┘ └──────────┘        │
│ ...                                           │
├───────────────────────────────────────────────┤
│ ↵ aplicar  r aleatório  / buscar  esc fechar  │  mono, cor apagada
└───────────────────────────────────────────────┘
```

- **Cores e fontes do app:**
  - fundo `#0e0913`, painel `#150a1e`, borda em `#efe9f5` com sombra dura `#8f7aa8`;
  - destaques em ciano `#4ef6ff` e rosa `#ff4fb8`;
  - Silkscreen, Schibsted Grotesk e IBM Plex Mono, com os woff2 dentro do plugin.
  - **Atualizado em 2026-12-04, decisão do Pedro:** as cores acima são só o visual de reserva. O app e o painel seguem o tema ativo do Omarchy (`~/.local/state/omarchy/current/theme/colors.toml`): fundo = `background`, texto = `foreground`, apagado = `muted`, ciano = `accent`, rosa = `magenta`; os tons intermediários saem de misturas entre fundo e texto (`ui/front/palette.js`, compartilhado com o plugin). O arquivo é relido só quando o tema muda, sem polling. Fontes e estilo continuam os do Atelier.
- **Dentro de uma categoria:** a mesma grade de cards, com "‹ categorias" no topo e Enter aplicando direto. A janela de detalhes fica só no app.
- **Cards:** iguais aos do app.
  - selo de tipo (`▶ cena`, `▶ vídeo`) e selo de peso (seção 6);
  - contorno ciano ao passar o mouse;
  - capa com `PreserveAspectCrop` sobre a miniatura smartcrop do índice.
- **Desempenho:** o painel só existe enquanto está aberto (Loader). Lê `index.json` uma vez por abertura e carrega no máximo as capas visíveis (`sourceSize` do tamanho do card).

### 5. Explorar (fase final)

- Mora no app Atelier, não no painel: tem mais espaço e não carrega rede na shell.
- **Wallhaven:** API pública v1, só SFW, 24 itens por página.
- **Workshop:** `IPublishedFileService/QueryFiles` com a chave do Pedro, filtrando `Scene` e `Video` e descartando `Web`.
- **Limites:** HTTPS fixo, timeout de 10 s, resposta de até 2 MB, strings truncadas e ids validados.
- **Miniaturas:** carregadas da URL e mantidas só em memória.
- **Wallhaven:** aplicar ou salvar baixa o arquivo para a pasta gerenciada pelo Atelier.
- **Workshop:** instalar abre a página do item na Steam (`steam://url/CommunityFilePage/<id>`); o Pedro se inscreve e o Atelier detecta o item na pasta do Workshop.

### 6. Aviso de peso por wallpaper

O Pedro quer saber quais wallpapers pesam mais. Cada item recebe um nível **Leve / Médio / Pesado**, com os números na dica (tooltip).

- **Medição real (preferida).** Quando uma cena ou vídeo roda, o supervisor amostra o processo do renderer daquele monitor:
  - quem é medido: `linux-wallpaperengine` para cenas e `owe-render` para vídeos;
  - VRAM pelo `nvidia-smi --query-compute-apps` (por PID), CPU e RAM por `/proc/<pid>`;
  - quando: só nos primeiros ~30 s de cada execução, a cada 5 s, guardando o pico. Fora dessa janela nada é amostrado, para a medição não virar custo;
  - o resultado vai para o store do Atelier com data e versão do renderer, e uma nova execução atualiza a medição.
- **Estimativa (antes da primeira execução, e no Explorar).**
  - vídeos: resolução, fps e bitrate via `ffprobe` (ou os metadados da API no Explorar);
  - cenas: tamanho do pacote e tags como "Audio responsive";
  - sempre marcada como "estimativa", porque o tamanho do arquivo é um indicador fraco (verificado: cenas de 1 a 49 MB, e um vídeo de 339 MB pelo linux-wallpaperengine ocupando 988 MiB de VRAM).
- **Limites propostos** (para a GTX 1650 de 4 GB, ajustáveis nas configurações):

  | Nível | VRAM | CPU |
  |---|---|---|
  | Leve | < 300 MB | < 5% de um núcleo |
  | Médio | 300 a 700 MB | 5 a 15% |
  | Pesado | > 700 MB | > 15% |

  O nível é o pior dos dois critérios.
- **Onde aparece:** selo no card do app, nos itens do painel e nos resultados do Explorar (só estimativa). Filtro "esconder pesados" na grade.
- Imagens paradas não são medidas: o custo delas é desprezível.

## Ordem de entrega

1. **Spike de verificação (descartável).** Antes do resto, responder:
   - `--screenshot` encerra o renderer sozinho, e quanto tempo leva?
   - O OWE toca o vídeo num monitor só (`skip`)?
   - Um plugin `["service","bar-widget"]` carrega?
   - A troca entre foto e cena ao vivo pisca?
2. Plugin `atelier.background` e supervisor de cenas, rodando em paralelo ao per-monitor-background até a troca. Depois da troca, desativar o antigo e manter o backup.
3. Índice, categorias, capas smartcrop e `atelier-cli`. Grade do app com `PreserveAspectCrop`. Medição e selo de peso (seção 6).
4. Painel na barra, com o visual do Pedro.
5. Explorar.

## Critérios de aceite (medidos)

- **Cena coberta:** em até N+2 s não há processo `linux-wallpaperengine` naquele monitor, e o `nvidia-smi` mostra a VRAM liberada.
- **Tela cheia no monitor 1:** a cena do monitor 2 continua animando.
- **Desktop parado:** supervisor e plugin abaixo de 0,5% de CPU por 60 s (`pidstat`).
- **Áudio:** nenhum wallpaper toca som; nenhum stream do linux-wallpaperengine aparece no `pactl list sink-inputs`.
- **Omarchy:** `omarchy-theme-set` e `omarchy-theme-bg-set` continuam trocando o fundo; o fundo por monitor sobrevive a `omarchy restart shell`.
- **GameMode:** os hooks continuam liberando a VRAM das cenas durante jogos.
- **Peso:** depois de rodar uma cena por 30 s, o selo mostra o nível e a VRAM medida, com diferença de até 10% para o `nvidia-smi` no mesmo momento. Fora dos primeiros 30 s o supervisor não chama o `nvidia-smi`.
- **Painel:** abre em menos de 300 ms com a biblioteca atual (~100 itens) e nunca mostra markup de dados como rich text.
- **Testes:** os existentes continuam passando; a regra do supervisor, o índice e as categorias ganham testes com dados falsos de `hyprctl`.

## O que fica para o construtor decidir

- Nome final do comando (`atelier-cli` ou subcomandos de `run-atelier`).
- Formato exato do `index.json` e do store de categorias.
- Valor padrão de N (proposta: 5 s) e o atraso dos eventos (proposta: 300 ms).
- Ajuste fino dos limites de peso e da fórmula de estimativa.
- Como o plugin mostra a foto por baixo da cena ao vivo sem piscar (ordem das camadas).
- Plugin único ou plugin irmão para o painel, conforme o spike.

## Cuidados com o trabalho em andamento

O repositório tem mudanças do Pedro sem commit: `atelier/playback_policy.py`, `packaging/engine_bridge.py`, `tools/activate.py` e `tests/core/test_activation.py` (Brain T-008). O supervisor da seção 2 nasce desse código. Antes de mexer nele, combinar com o Pedro se essas mudanças entram em commit como estão.
