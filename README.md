# Atelier

Um gerenciador de wallpapers e temas para o Omarchy, feito para o meu próprio desktop.

Comecei o Atelier porque meus wallpapers estavam espalhados: umas imagens em pastas, outras no Steam Workshop do Wallpaper Engine, e cada troca de fundo significava mexer em tema, cores e monitor separadamente. Eu queria um lugar só, bonito de usar, onde eu escolhesse o wallpaper, visse as cores que combinam com ele e aplicasse tudo de uma vez, em cada monitor.

![Biblioteca do Atelier](assets/preview.png)

## O que ele faz

**Biblioteca.** Junta as imagens do meu computador e os wallpapers do Workshop (cenas e vídeos) numa grade só. Clicando em um, abre uma janela com as cores tiradas da imagem, a escolha do monitor e o que fazer com o tema do sistema: combinar com o wallpaper, manter o atual ou escolher outro. Embaixo fica sempre o que está em uso agora.

**Explorar.** Três vitrines sem baixar nada até eu decidir:
- **Wallhaven:** só as prévias são carregadas; a imagem inteira vem quando eu aplico ou salvo.
- **Workshop:** busca cenas e vídeos do Wallpaper Engine (populares, recentes, mais votados), com anime escondido por padrão. Instalar abre a página na Steam; quando o download termina, o item aparece como instalado.
- **Temas:** os temas da página do Omarchy. Instalar só baixa; aplicar é outro clique.

**Seletor em carrossel.** Dois cliques no desktop abrem um carrossel com todos os meus wallpapers (favoritos e usados recentemente primeiro). Troco de item com as setas ou a roda do mouse, aplico com Enter ou clicando no card e fecho com Esc. O card do centro anima quando é um vídeo ou uma cena com prévia animada.

**Peso de cada wallpaper.** Cenas e vídeos ganham um selo Leve, Médio ou Pesado, medido de verdade (memória de vídeo e CPU) nos primeiros segundos em que rodam.

**Temas.** Mostra os temas do Omarchy e os que eu criei, com um editor de paleta. Dá para gerar uma paleta a partir do wallpaper atual, ajustar as cores e salvar como tema novo.

![Temas e editor de paleta](assets/temas.png)

Também cuida de uma parte menos visível: o fundo é desenhado por um plugin próprio do Atelier no Omarchy. As cenas e vídeos do Wallpaper Engine só rodam quando o fundo está à vista; se um monitor fica coberto, a cena vira uma foto e o renderizador é fechado, liberando a memória de vídeo, e uma tela cheia num monitor não congela o outro.

## Como foi feito

- **Python** com **PySide6** e interface em **QML**
- Integração com o **Omarchy**, o **Hyprland** e a shell **Quickshell**
- **linux-wallpaperengine** para as cenas do Workshop
- **FFmpeg** para miniaturas e leitura de imagens
- A interface tem um design próprio, com um toque de pixel art e as fontes Silkscreen, Schibsted Grotesk e IBM Plex Mono. As cores acompanham o tema do Omarchy que estiver ativo, então o app muda junto quando eu troco de tema (ou quando aplico um wallpaper com as cores dele)

## Estado do projeto

**Versão 0.5.0.** Por enquanto o Atelier é um projeto pessoal. Ele funciona no meu computador, com Arch Linux, Omarchy e dois monitores, e depende de detalhes dessa configuração. Ainda não está pronto para instalar em outra máquina.

A ideia é que isso mude. Conforme o projeto amadurecer, quero deixá-lo independente do meu ambiente, com uma instalação simples, para que outras pessoas que usam Omarchy também possam usar.

Se quiser rodar mesmo assim (no Omarchy, com PySide6 instalado):

```
./run-atelier                     # só olha a biblioteca, sem mexer no desktop
./run-atelier --enable-desktop    # aplica wallpapers e temas de verdade
./run-atelier --demo              # demonstração com imagens de exemplo
```

## Próximos passos

- Uma instalação que funcione fora do meu computador.

## Licença das fontes

As fontes em `ui/front/fonts` usam a SIL Open Font License 1.1. Os detalhes estão em `ui/front/fonts/OFL.txt`.
