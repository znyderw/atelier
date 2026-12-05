# Spike: `linux-wallpaperengine --screenshot` (2026-12-05)

Comando base (monitor HDMI-A-1, sem cena; cena `1140165255`, tipo scene):
`linux-wallpaperengine --silent --fps 30 --layer background --assets-dir <assets> --screen-root HDMI-A-1 --screenshot <png> --bg <projeto>`

## Resultado

- **Sai sozinho depois da captura? Não.** Em todas as execuções o processo continuou renderizando até o `timeout` (SIGTERM, rc 124). Quem captura precisa matar o renderer.
- **Formato:** PNG normal (`PNG image data, 1080 x 1920, 8-bit/color RGB`), na resolução do monitor (HDMI-A-1 é retrato 1080x1920). Conteúdo correto, a cena renderizada.
- **Tempo:** não é confiável. Em ~25 execuções (layers background/bottom/top, `--window`, `--no-fullscreen-pause`, delays 1/5/30, cena e vídeo) o arquivo só apareceu 2 vezes, e nas duas coincidiu com a troca de um renderer por outro no mesmo monitor (mtime logo após o fim do `timeout` anterior), não com um tempo fixo após o início. Nas demais, nada foi escrito mesmo após 100 s.
- **Causa provável (não confirmada):** a captura conta frames (`--screenshot-delay`, padrão 5, é em frames) e frames dependem do compositor entregar frame callbacks à superfície; com `omarchy-background` no mesmo monitor, o renderer parece não receber frames.
- **`--screenshot-delay 30`:** não deu para comparar qualidade; nenhuma captura saiu com ele (nem com 5 na maioria). Não há evidência de mudança.
- **Vídeo Workshop (`3814741826`, type video):** `--screenshot` não produziu arquivo (2 tentativas, até 40 s).

## Decisão para a Task 4

Não depender de `--screenshot` para ser um passo síncrono. O supervisor sobe o renderer normal (sem `--screenshot`) e trata a captura como oportunista: se o arquivo aparecer, ótimo; senão, mantém o fallback (preview.jpg do projeto). Se usar `--screenshot`, manter o padrão `--screenshot-delay 5`, observar o arquivo por alguns segundos e reiniciar o renderer sem a flag assim que existir (ou ao estourar um tempo limite).
