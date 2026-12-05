# Atelier etapa 3: lista única no painel, selo de peso, capas recortadas e atelier-cli

Data: 2026-12-05. Continua o design `2026-12-04-atelier-background-panel-design.md`
(seções 3, 4 e 6). Esta etapa **substitui** a seção 3 daquele documento: as
categorias saíram.

## Intenção

O Pedro usa o painel da barra para trocar de wallpaper. No painel de teste, as
tags do Workshop viraram dezenas de categorias com 2 ou 3 itens, e achar um
wallpaper exige abrir uma por uma. Nas palavras dele: "seria bem melhor deixar
já tudo listado do que ficar colocando em categorias". Ele também quer saber
quais wallpapers pesam mais na GTX 1650 de 4 GB, onde a VRAM é o gargalo nos
jogos ("está faltando a etiqueta [de peso] no detalhes").

## Objetivos

1. **Painel com a biblioteca inteira numa grade só** (~100 itens, rolando), sem
   categorias. Ordem: favoritos, depois os aplicados recentemente (o mais
   recente primeiro), depois o resto em ordem alfabética.
2. **Filtros em abas** no painel: `todos · imagens · cenas · vídeos · ★`. A tecla
   `Tab` passa para a próxima aba (`Shift+Tab` volta).
3. **Busca** no nome e nas tags do Workshop (originais em inglês e o nome em
   português da tabela `TAG_NAMES` de hoje), sem distinguir maiúsculas.
4. **Selo de peso** Leve / Médio / Pesado em cenas e vídeos, medido de verdade,
   no app (card e detalhes) e no painel (cards e linha "EM USO", com os números).
5. **Capas recortadas** pela parte mais interessante da imagem
   (`vipsthumbnail --smartcrop attention`).
6. **`atelier-cli`** para aplicar, sortear, ver o atual e reindexar, usado pelo
   painel e disponível para atalhos de teclado.

## Não-objetivos

- Categorias, coleções, renomear ou ocultar categorias. Nenhuma tela de
  categorias no app.
- Estimativa de peso antes da primeira execução (ver Decisões).
- Medir imagens paradas (custo desprezível).
- Limites de peso editáveis na interface. Ficam como constantes nesta etapa.
- Explorar (etapa 5).

## Anti-objetivos (falha mesmo que "funcione")

- Qualquer amostragem fora dos primeiros 30 s de cada execução de renderer, ou
  qualquer laço periódico com o desktop parado. O supervisor continua em ~0%
  de CPU parado.
- Quebrar o motor de fundo entregue na etapa 2: `--silent`, desligar com 5 s
  coberto, foto por cima, suspensão do GameMode, limite de quedas.
- O painel travar ou atrasar a barra: abrir em menos de 300 ms com ~100 itens.
- Mostrar texto vindo de arquivos (nomes, tags) como rich text. Todo texto
  usa `Text.PlainText`.
- Um selo de peso que não veio de medição.

## Restrições e fatos verificados

- O painel de teste é o plugin `packaging/panel-plugin/` e lê
  `~/.cache/atelier/panel-index.json`, gerado por `tools/panel.py`
  (`index` e `apply <id> <monitor>`). O formato atual é a versão 1, com
  `categories`.
- `Desktop.apply_wallpaper(item, monitor)` em `atelier/core.py` é o caminho
  único de aplicação, usado pelo app e pelo painel.
- `Store.update` grava um backup a cada mudança em `preferences.json`.
- O supervisor (`atelier/supervisor.py`) é o único processo que inicia e
  encerra renderers (`RendererPool.start/stop`) e sabe o PID de cada um. Ele
  acorda só por eventos e prazos (`tick()` devolve o próximo prazo). Vídeos do
  Workshop também rodam no linux-wallpaperengine, então há um tipo só de
  processo a medir.
- **VRAM por processo:** `nvidia-smi --query-compute-apps` **não** lista
  processos gráficos (tipo `G`). `nvidia-smi -q -d PIDS` lista todos, com
  `Process ID` e `Used GPU Memory : N MiB` (verificado com o driver 615.78).
- `vipsthumbnail`, `ffprobe` e `nvidia-smi` estão instalados.
- A grade do app e o painel já usam `PreserveAspectCrop`.
- Workshop: 85 itens (70 cenas, 12 vídeos); cenas de 1 a 49 MB; um vídeo de
  339 MB ocupou 988 MiB de VRAM, portanto o tamanho do arquivo não prevê o peso.

## Abordagens consideradas (medição de peso)

| | Abordagem | Prós | Contras |
|---|---|---|---|
| **A (escolhida)** | O supervisor mede o renderer que ele mesmo iniciou, em prazos de 5 s nos primeiros 30 s. | Sabe o PID e o momento exatos; nenhum processo novo; usa o mecanismo de prazos que já existe. | Amostrar bloqueia o laço do supervisor por alguns ms a cada 5 s, durante 30 s. |
| B | Medidor separado, chamado pelo plugin quando a cena fica ao vivo. | Isolado do supervisor. | Mais uma peça na shell; precisa descobrir o PID por fora. |
| C | Botão "medir" no app que roda a cena escondida por 30 s. | Mede antes de usar. | Disputa a GPU com o fundo e gasta justamente o que se quer economizar. |

O "como" foi deixado para o Claude; a escolha A é dele.

## Desenho

### 1. Peso (`atelier/weight.py`, supervisor)

- **Amostragem no supervisor.** Quando `RendererPool.start` dá certo para um
  monitor, o supervisor agenda amostras em +5, +10, …, +30 s daquele início
  (prazos entram no `tick()` como os demais). Cada amostra lê:
  - VRAM do PID do renderer: uma chamada `nvidia-smi -q -d PIDS` (timeout 3 s),
    procurando o bloco com aquele `Process ID`;
  - CPU: diferença de `utime+stime` em `/proc/<pid>/stat` desde a amostra
    anterior, em % de um núcleo.
  Guarda o pico de cada um. Se o renderer parar ou o monitor for coberto antes
  de +30 s, as amostras pendentes daquele monitor são canceladas.
- **Quando grava:** com pelo menos 3 amostras válidas (15 s rodando). Grava em
  `~/.local/share/atelier/weights.json`, um objeto por id do projeto Workshop:
  `{"vram_mib": int, "cpu_pct": float, "measured": "<ISO-8601 UTC>",
  "samples": int}`. O supervisor é o único escritor (gravação atômica). Uma
  nova execução completa substitui a medição anterior daquele projeto.
- Falha do `nvidia-smi` (ausente, timeout, saída sem o PID) não é erro visível:
  a amostra conta como inválida e nada é gravado se não chegar a 3.
- **Nível** (`atelier/weight.py`, `level(entry) -> 'leve'|'médio'|'pesado'|None`):

  | Nível | VRAM | CPU (% de um núcleo) |
  |---|---|---|
  | Leve | < 300 MiB | < 5% |
  | Médio | 300 a 700 MiB | 5 a 15% |
  | Pesado | > 700 MiB | > 15% |

  O nível é o pior dos dois. Sem medição, `None`.
- **No app:** selo no card (ao lado do selo de tipo, por exemplo
  `▶ cena · pesado`) e, nos detalhes, a linha
  `peso: pesado · 812 MiB de vídeo · 9% de CPU · medido em 05/12`. Sem medição:
  nenhum selo no card e, nos detalhes, `peso: ainda não medido — aplique para
  medir`. No menu de filtros da biblioteca, um item novo **esconder pesados**.

### 2. Índice (`atelier/index.py`, versão 2)

Substitui `tools/panel.py build`. Arquivo `~/.cache/atelier/index.json`:

```json
{"version": 2, "generated": 1765000000,
 "current": {"DP-1": "<id>", "HDMI-A-1": "<id>"},
 "items": [{"id": "...", "name": "...", "origin": "Workshop|Local",
            "kind": "Estático|Cena|Vídeo", "thumb": "/abs/path.png",
            "favorite": true, "recent": 3, "search": "nome tags em minúsculas",
            "weight": {"level": "pesado", "vram_mib": 812, "cpu_pct": 9.0} }]}
```

- `items` já vem na ordem final: favoritos; depois `recent` crescente
  (0 = aplicado por último); depois nome em ordem alfabética (sem acento,
  minúsculas). `recent` é `null` para quem nunca foi aplicado. `weight` é
  `null` sem medição.
- `search` junta o nome, as tags originais do Workshop e os nomes em português
  de `TAG_NAMES`, tudo em minúsculas.
- Miniaturas geradas em paralelo (`ThreadPoolExecutor`, até `os.cpu_count()`).
- **Recentes:** `~/.local/share/atelier/recent.json`, lista de até 50 ids, o
  mais recente primeiro. Fica fora de `preferences.json` para não gerar um
  backup a cada aplicação. `Desktop.apply_wallpaper` registra o id depois de
  uma aplicação confirmada (sob lock), então app e painel contam igual.
- **Quando regenera:** depois de cada `apply` pelo `atelier-cli`; quando o app
  importa, remove ou favorita um item (em segundo plano); no `reindex`; e
  quando o painel abre com um índice de mais de 300 s (como hoje). O supervisor
  não regenera o índice; um peso novo aparece na próxima regeneração.

### 3. Miniaturas (`atelier/thumbnails.py`)

- `ThumbnailCache.get` passa a usar
  `vipsthumbnail <src> --smartcrop attention -s 640x360 -o <tmp>.png`, com o
  token de cache trocado para `640x360-smart-v2` (as antigas saem pelo `prune`).
- Se o vips falhar, cai no ffmpeg atual (sem recorte). App e painel usam o
  mesmo cache.

### 4. `atelier-cli` (executável na raiz do repositório)

```
atelier-cli apply <id> [--monitor M]
atelier-cli random [--kind imagens|cenas|videos|favoritos] [--monitor M]
atelier-cli current [--monitor M]      # imprime id e nome
atelier-cli reindex
```

- `--monitor` omitido = monitor focado (`hyprctl -j monitors`, campo `focused`).
- `random` sorteia entre os itens do tipo pedido, evitando o que já está no
  monitor quando houver outra opção.
- Erros vão para stderr com código 1; nada de traceback para o usuário.
- `tools/panel.py` é removido; o painel chama `atelier-cli`.

### 5. Painel da barra (`packaging/panel-plugin/Panel.qml`)

```
┌─────────────────────────────────────────────┐
│ ATELIER        DP-1  HDMI-A-1      ⤮ aleat. │
│ [miniatura]  EM USO                         │
│              Black Souls - Grimm Despair    │
│              cena · pesado · 812 MiB        │
│ todos  imagens  cenas  vídeos  ★            │
│ buscar ____________________________________ │
│ ┌──────┐ ┌──────┐ ┌──────┐                  │
│ │★ cena│ │ leve │ │      │  todos os itens  │
│ └──────┘ └──────┘ └──────┘                  │
│ ↵ aplicar  r aleatório  tab filtro  / buscar│
└─────────────────────────────────────────────┘
```

- Abre direto na grade (sem tela de categorias e sem "‹ categorias").
- Aba ativa filtra pelo tipo; `★` mostra só favoritos. A busca filtra dentro da
  aba ativa, por `search`.
- `r` aplica um aleatório entre os itens visíveis (aba + busca); o botão
  "⤮ aleat." faz o mesmo.
- Card: selo de tipo, selo de peso quando houver, ★ nos favoritos, contorno no
  item em uso, tudo como no app.
- Lê só a versão 2 do índice; com o arquivo ausente ou de outra versão, mostra
  "atualizando…" e roda `atelier-cli reindex`.
- Abrir o painel volta para a aba `todos`, busca vazia, cursor no primeiro item.

## Esclarecimentos (da revisão do construtor)

- **Processo do `atelier-cli apply`:** roda `Desktop.apply_wallpaper` no próprio
  processo, como `tools/panel.py apply` faz hoje. Não fala com o app. O
  supervisor fica sabendo pelo caminho de sempre (o plugin manda o `want`) e
  começa a medir quando inicia o renderer. `recent.json` usa um lock próprio
  (`recent.lock`), igual para app e CLI.
- **O que é medido:** o `RendererPool` faz `Popen` direto do executável, então
  o PID é o próprio renderer. Mesmo assim a amostra soma o PID e os
  descendentes (lidos de `/proc/<pid>/task/*/children`), na VRAM e na CPU. Se
  nenhum PID da árvore aparecer no `nvidia-smi`, a amostra é inválida. Um teste
  com a saída real do `nvidia-smi -q -d PIDS` fixa o parser.
- **Mesmo projeto em dois monitores e novas execuções:** cada monitor tem seu
  próprio cronograma. Ao gravar, vale a última execução **válida** (3 ou mais
  amostras), mesmo que ela dê um valor menor que a anterior: a medição mais
  nova reflete o renderer atual.
- **Tipos:** `imagens` = `Estático`, `cenas` = `Cena`, `vídeos` = `Vídeo`.
  Itens `Estático` têm `weight: null` sempre.
- **Ids:** os ids atuais são estáveis (`workshop:<n>` e `image:<sha256>`) e
  servem para `atelier-cli apply`. Recentes usam o id do item. Pesos usam o
  número do projeto Workshop (o nome da pasta). O `search` dos itens locais
  tem só o nome.
- **Painel com índice frio ou lento:** o painel continua com o `FileView`
  com `watchChanges` de hoje. Mostra o índice que existir (ou "atualizando…"
  sem índice) e recarrega sozinho quando o arquivo é reescrito. Falha do
  `reindex` aparece na linha de status do painel.
- **Onde o painel acha o `atelier-cli`:** caminho absoluto do repositório,
  como o `helper` do painel faz hoje (`~/Projects/omarchy-wallpaper-manager`).
- **Miniaturas antigas:** o `prune` já roda depois de cada miniatura nova
  gerada (no app, no índice e no CLI); as de token antigo são as mais velhas e
  saem primeiro quando o limite de 256 MB é atingido.

## Decisões do Claude (o Pedro pode reverter)

- **Sem estimativa de peso.** O design anterior previa uma estimativa pelo
  arquivo; ela foi descartada porque o tamanho não prevê a VRAM (fato acima) e
  um selo chutado engana. Custo: itens nunca aplicados ficam sem selo.
- Recentes em arquivo próprio, fora de `preferences.json`.
- Mínimo de 3 amostras (15 s) para gravar uma medição.
- Miniaturas em 640x360 para app e painel (um cache só).
- Itens nunca aplicados ficam em ordem alfabética depois dos recentes.
- "esconder pesados" só no app; o painel não tem esse filtro.

## Critérios de aceite (medidos)

- Depois de uma cena rodar 30 s, `weights.json` tem a entrada dela, e a VRAM
  difere em até 10% do valor do `nvidia-smi` para aquele PID no mesmo momento.
- Fora dos 30 s iniciais, o supervisor não executa `nvidia-smi` (verificado
  com `strace -f -e trace=execve` ou contagem em teste).
- Desktop parado: supervisor abaixo de 0,5% de CPU por 60 s.
- Painel abre em menos de 300 ms com a biblioteca atual e mostra os favoritos,
  depois o último aplicado.
- Aplicar pelo app faz o item subir para o topo dos recentes no painel.
- Buscar "medieval" acha os itens com a tag `Medieval`.
- Todos os testes atuais continuam passando; índice, ordem, recentes, nível,
  parser do `nvidia-smi` e prazos de amostragem ganham testes com dados falsos.

## O que fica para o construtor

- Nomes internos de funções e a divisão exata entre `atelier/index.py` e o
  `atelier-cli`.
- Como o painel desenha as abas (reaproveitar o estilo das abas de monitor).
- Onde exatamente entram as chamadas de reindex no app.
