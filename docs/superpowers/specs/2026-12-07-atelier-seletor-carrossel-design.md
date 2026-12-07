# Atelier — seletor em carrossel (design)

Data: 2026-12-07 · Status: aguardando aprovação do Pedro

## Intenção

O Pedro troca de wallpaper com dois cliques no meio da tela. Hoje isso abre o seletor de imagens do próprio Omarchy (fatias inclinadas com o nome embaixo), chamado pelo plugin de fundo do Atelier através de código herdado do per-monitor-background. Ele quer um seletor com outra cara: uma fileira de cartões verticais estreitos e arredondados, o selecionado aberto grande no meio em 16:9, um selo de tipo em cada cartão e uma rolagem suave em que o cartão do meio encolhe enquanto o próximo cresce (referência: vídeo do r/unixporn em 0:40). Se o wallpaper do meio é animado, ele aparece animado no seletor.

O protótipo aprovado ("ficou perfeito, pode usar esse") está em `docs/superpowers/specs/2026-12-07-seletor-prototipo.qml`. É a referência visual e de movimento. Valores dele que viram requisito estão na seção "Aparência e movimento".

O painel da barra (ícone de TV) sai: o Pedro quase não usa ("eu acho que podemos remover o painel, eu sinceramente nem uso muito").

## Objetivos

- Dois cliques na área de trabalho abrem o carrossel do Atelier naquele monitor; escolher aplica naquele monitor.
- Mesmo visual e movimento do protótipo (sem bordas).
- O cartão do meio anima quando o item tem animação disponível; os outros são fotos.
- Zero custo com o seletor fechado (nada carregado, nada rodando).
- Remover o painel da barra e a dependência do seletor do Omarchy e do código do per-monitor-background para escolher.

## Fora do escopo

- Busca, abas por tipo, sorteio, favoritar ou escolher outro monitor dentro do carrossel.
- Rodar a cena de verdade (linux-wallpaperengine) dentro do cartão.
- Mudar o efeito do fundo ao aplicar (o fundo continua como hoje: imagem esmaece, cena entra pela foto).
- Mudar o app ou o `atelier-cli` além do necessário abaixo.

## Anti-objetivos (seria fracasso mesmo funcionando)

- O seletor deixar a placa de vídeo ou a CPU ocupadas depois de fechado, ou travar a área de trabalho ao abrir.
- Animação de rolagem engasgando com os ~220 itens.
- Perder um clique: dois cliques que não abrem nada sem nenhum aviso.

## Abordagens consideradas

1. **Seletor dentro do plugin de fundo do Atelier** (`io.github.znyderw.atelier-background`). Escolhida. O plugin já recebe o duplo clique, sabe o monitor e é dono do fundo; o seletor vira um arquivo QML a mais carregado só quando aberto.
2. Plugin separado do tipo "overlay", como o `omarchy.image-picker`. Mais uma peça para instalar e ligar, e precisaria de outro canal para saber o monitor. Descartada.
3. Reestilizar o seletor do Omarchy. É arquivo do sistema (`/usr/share/omarchy/shell/plugins/image-picker`); a próxima atualização desfaz. Descartada.

## Como funciona

### Abrir

- O duplo clique esquerdo na área de trabalho de um monitor, e os comandos IPC já existentes `omarchy-shell background pick <monitor>` e `pickFocused`, abrem o carrossel naquele monitor. Mantém os nomes do IPC para não quebrar quem já chama.
- Se o carrossel já está aberto em algum monitor, um novo pedido fecha o anterior e abre no novo.
- Ao abrir, ele lê `~/.cache/atelier/index.json` (o mesmo índice do painel, gerado pelo `atelier-cli`). A ordem é a do índice: favoritos, recentes, resto em ordem alfabética.
- O item selecionado ao abrir é o atual daquele monitor (`current[<monitor>]` do índice). Se não houver, o primeiro.
- Se o índice não existe ou está ilegível: o carrossel não abre e aparece uma notificação "atelier: lista de wallpapers indisponível. rode atelier-cli reindex." (via `notify-send`), e o plugin dispara `atelier-cli reindex` em segundo plano.

### Navegar

- ← / → e roda do mouse (um passo por "clique" de roda, 120 unidades, horizontal ou vertical) mudam o selecionado.
- Clique num cartão estreito traz ele para o meio.
- Esc ou clique fora dos cartões fecham sem aplicar. (Perder o foco não fecha: ver Esclarecimentos, item 7.)

### Aplicar

- Enter ou clique no cartão do meio: fecha o carrossel na hora e roda `atelier-cli apply <id> --monitor <monitor>` em segundo plano. O `atelier-cli` já aplica pela ponte `atelierApply` do próprio plugin e atualiza o índice.
- Se o `atelier-cli` sair com erro, notificação com a mensagem dele (primeira linha do stderr, até 200 caracteres), título "atelier".
- Escolher o item que já está no monitor só fecha.

### Animação no cartão do meio

- O índice ganha o campo `anim` (string, caminho absoluto ou ""):
  - vídeo do Workshop: o arquivo de vídeo do projeto (`file` do `project.json`), se existir;
  - cena do Workshop com `preview.gif` na pasta do projeto: esse GIF;
  - qualquer outro caso: "".
- Só o cartão do meio carrega a animação: GIF com `AnimatedImage`, vídeo com `Video` do QtMultimedia, sempre mudo e em loop. Ao sair do meio, a animação é descarregada (não só pausada).
- A foto (miniatura do índice) fica por baixo; a animação aparece por cima quando carrega. Se a animação falhar, fica a foto.

### Fechado = nada

- Todo o carrossel fica num `Loader` desativado quando fechado. Fechar destrói a janela, as imagens e o player.

## Aparência e movimento (do protótipo)

- Janela em camada Overlay do layer-shell, tela inteira do monitor, teclado exclusivo enquanto aberta, sem reservar espaço (`ExclusionMode.Ignore`), namespace `atelier-selector`.
- Fundo da tela escurecido com preto a 35% de opacidade.
- Cartões: altura 430 px; o do meio 16:9 (764 px); os outros 96 px de largura; espaço de 10 px; cantos de 18 px; sem borda.
- Cartões estreitos: escala 0,94 e véu preto a 25%. O do meio: escala 1, sem véu.
- Troca de cartão: largura, escala, véu e posição da fileira animam em 380 ms, `Easing.OutCubic`; o cartão selecionado fica centralizado.
- Selo no canto inferior direito de cada cartão: `IMG`, `CENA` ou `VID` (de `kind`: Estático, Cena, Vídeo), monoespaçado 10 px, negrito, texto claro sobre preto a 80%, cantos de 4 px.
- Nome do selecionado centralizado logo abaixo da fileira, 20 px, claro com contorno escuro.
- Abrir: escurecido entra em 260 ms; a fileira entra deslizando 260 px da direita em 420 ms (`OutCubic`) com opacidade em 300 ms.
- Miniaturas carregadas de forma assíncrona e com `sourceSize.height` igual à altura do cartão.
- Cores fixas como no protótipo (não seguem o tema): o seletor fica sobre o wallpaper, e preto/branco funciona em qualquer tema.

## Remover o painel da barra

- Tirar o widget `io.github.znyderw.atelier` do layout da barra (`~/.config/omarchy/shell.json`), com backup do arquivo antes, e desativar o plugin, do jeito que o Omarchy faz (sem reordenar o resto da barra).
- Mover a pasta instalada `~/.config/omarchy/plugins/io.github.znyderw.atelier` para `~/.local/share/atelier/backups/`.
- No repositório: apagar `packaging/panel-plugin/`, `tests/ui/tst_panel.qml` e o que só existe para instalar o painel. O `atelier-cli` e o índice continuam (o carrossel usa).
- README e docs: o painel sai; entra o seletor.

## Remover o caminho antigo de escolha

- A ação `pick` de `packaging/engine_bridge.py` e a carga do módulo do per-monitor-background que ela usa saem. `openSelector` passa a abrir o carrossel. `applyPickerSelection` continua (é usada pelo `atelierApply`).

## Testes esperados

- Python: o índice traz `anim` certo para vídeo com arquivo, vídeo sem arquivo, cena com e sem `preview.gif`, imagem.
- QML (lógica em um `.js` testável): índice inicial pelo `current` do monitor (com fallback para 0), mapeamento de selo, passo da roda, montagem do comando de aplicar (sem shell, argumentos em lista), "mesmo item só fecha".
- Conferência no desktop: abrir pelos dois cliques nos dois monitores, rolar, aplicar imagem, cena e vídeo, Esc; checar que depois de fechar não sobra processo nem uso de GPU do seletor; e que o supervisor não trata o seletor como tela cheia (a cena continua rodando com ele aberto).

## Deixado para quem constrói

- Divisão em arquivos dentro do plugin de fundo (sugestão: `Selector.qml` + `selector.js`).
- Como o Loader é posicionado por monitor (um por tela ou um só que escolhe a tela).
- Detalhes do backup e da desativação do painel, desde que reversíveis.

## Esclarecimentos (depois da leitura do revisor)

Decisões do agente, para o Pedro conferir:

1. **Seletor e supervisor.** A janela é uma camada do layer-shell, não um cliente do Hyprland, então o supervisor não deve tratá-la como tela cheia. Se a conferência mostrar que a cena pausa ou fecha com o seletor aberto, ajustar a política do supervisor para ignorar o namespace `atelier-selector` está no escopo.
2. **Campo `anim`.**
   - Vídeo (`kind` Vídeo): `file` do `project.json`, resolvido em relação à pasta do projeto. Só vale se o caminho resolvido ficar dentro da pasta do projeto e for um arquivo comum.
   - Cena com `preview.gif`: vale com as mesmas regras.
   - Qualquer outro caso, inclusive `project.json` ilegível: "".
3. **`engine_bridge.py`.** A carga do `picker.py` antigo sai inteira, junto com a ação `pick`, o `module.STEAM=` (que já não era usado) e o `sys.path` do helper antigo. `render` usa `renderer_command` e `run_renderer` do próprio Atelier, e `palette` usa `atelier.service`. Se algum teste mostrar dependência real do módulo antigo, ela é mantida e anotada.
4. **Índice desatualizado.** Não há checagem extra. Uma miniatura que falta vira um cartão escuro, e aplicar um item que sumiu mostra o erro do `atelier-cli` na notificação.
5. **Arquivo do índice.** É `~/.cache/atelier/index.json`, que é o que o painel lia. O `panel-index.json` é sobra da versão de teste e é apagado na remoção do painel.
6. **Remoção do painel.** Um script em `tools/` com o mesmo cuidado do `background_switch.py`:
   - faz backup do `shell.json`;
   - roda `omarchy plugin disable io.github.znyderw.atelier`;
   - tira o widget do layout da barra sem mexer na ordem do resto;
   - move a pasta instalada para `~/.local/share/atelier/backups/`.

   Para desfazer, o mesmo script restaura o backup do `shell.json`, devolve a pasta e roda `omarchy plugin enable`.
7. **Foco.** O teclado fica exclusivo do seletor enquanto ele está aberto, então perder o foco não fecha nada. Assim, nenhum clique se perde ao abrir com dois monitores.
