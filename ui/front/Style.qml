pragma Singleton
import QtQuick

// Palette and type from the Atelier front design (Downloads/Atelier_front.html).
QtObject {
    readonly property color bg: '#0e0913'
    readonly property color panel: '#150a1e'
    readonly property color fg: '#efe9f5'
    readonly property color muted: '#8f849d'
    readonly property color dim: '#6a5f76'
    readonly property color soft: '#c9bfd6'
    readonly property color option: '#9a8fa8'
    readonly property color line: '#2a1c38'
    readonly property color border: '#3a2a4a'
    readonly property color tileBorder: '#2f2340'
    readonly property color shadow: '#8f7aa8'
    readonly property color cyan: '#4ef6ff'
    readonly property color pink: '#ff4fb8'
    readonly property color accent: cyan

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
}
