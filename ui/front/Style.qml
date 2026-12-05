pragma Singleton
import QtQuick
import 'palette.js' as Palette

// Type from the Atelier front design; colors from the Omarchy theme.
QtObject {
    // Colors follow the active Omarchy theme (Front.qml feeds `theme` from
    // atelierTheme); palette.js maps the theme roles and falls back to the
    // fixed Atelier look when no theme can be read.
    property var theme: ({})
    readonly property var _p: Palette.derive(theme)
    readonly property color bg: _p.bg
    readonly property color panel: _p.panel
    readonly property color tileFill: _p.tileFill
    readonly property color fg: _p.fg
    readonly property color muted: _p.muted
    readonly property color dim: _p.dim
    readonly property color soft: _p.soft
    readonly property color option: _p.option
    readonly property color line: _p.line
    readonly property color border: _p.border
    readonly property color tileBorder: _p.tileBorder
    readonly property color shadow: _p.shadow
    readonly property color cyan: _p.cyan
    readonly property color pink: _p.pink
    readonly property color accent: cyan
    readonly property color scrim: _p.scrim
    readonly property color hover: _p.hover

    readonly property FontLoader _sans: FontLoader { source: Qt.resolvedUrl('fonts/SchibstedGrotesk.woff2') }
    readonly property FontLoader _pixel: FontLoader { source: Qt.resolvedUrl('fonts/Silkscreen-Regular.woff2') }
    readonly property FontLoader _pixelBold: FontLoader { source: Qt.resolvedUrl('fonts/Silkscreen-Bold.woff2') }
    readonly property FontLoader _mono: FontLoader { source: Qt.resolvedUrl('fonts/IBMPlexMono-Regular.woff2') }
    readonly property FontLoader _monoMedium: FontLoader { source: Qt.resolvedUrl('fonts/IBMPlexMono-Medium.woff2') }
    readonly property string sans: _sans.status === FontLoader.Ready ? _sans.font.family : 'sans-serif'
    readonly property string pixel: _pixel.status === FontLoader.Ready ? _pixel.font.family : 'monospace'
    readonly property string mono: _mono.status === FontLoader.Ready ? _mono.font.family : 'monospace'

    function kindBadge(kind) { return kind === 'Vídeo' ? '▶ vídeo' : kind === 'Cena' ? '▶ cena' : '' }
    function originLabel(origin) { return origin === 'Workshop' ? 'workshop' : 'meu pc' }
    function weightBadge(item) { return item && item.weight ? item.weight.level : '' }
    function weightLine(item) {
        if (!item) return ''
        var w = item.weight
        if (!w) return item.kind === 'Estático' ? '' : 'peso: ainda não medido — aplique para medir'
        var m = /^\d{4}-(\d{2})-(\d{2})/.exec(w.measured || '')
        return 'peso: ' + w.level + ' · ' + (w.vram_mib !== undefined ? w.vram_mib + ' MiB de vídeo' : '? MiB de vídeo') + ' · ' + (w.cpu_pct !== undefined ? Math.round(w.cpu_pct) + '%' : '?') + ' de CPU' + (m ? ' · medido em ' + m[2] + '/' + m[1] : '')
    }
}
