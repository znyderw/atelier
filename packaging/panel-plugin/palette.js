.pragma library
// Atelier palette from an Omarchy theme (colors.toml). Shared by the app (Style.qml)
// and the bar panel, so both derive the same shades from the same roles.

// The fixed Atelier look, used when there is no readable theme.
var fallback = {
    background: '#0e0913', foreground: '#efe9f5', muted: '#8f849d',
    accent: '#4ef6ff', magenta: '#ff4fb8', dark_foreground: '#c9bfd6'
}

var HEX = /^#([0-9a-fA-F]{6})$/

function rgb(hex) {
    var n = parseInt(hex.slice(1), 16)
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}
function hex(c) {
    return '#' + c.map(function(v) { var s = Math.round(Math.max(0, Math.min(255, v))).toString(16); return s.length < 2 ? '0' + s : s }).join('')
}
// t = 0 gives a, t = 1 gives b.
function mix(a, b, t) {
    var x = rgb(a), y = rgb(b)
    return hex([x[0] + (y[0] - x[0]) * t, x[1] + (y[1] - x[1]) * t, x[2] + (y[2] - x[2]) * t])
}
function alpha(c, a) {
    var s = Math.round(a * 255).toString(16)
    return '#' + (s.length < 2 ? '0' + s : s) + c.slice(1)
}

// `"key" = "#rrggbb"` lines; anything else is ignored.
function parseToml(text) {
    var out = {}
    String(text || '').split('\n').forEach(function(line) {
        var m = line.match(/^\s*"?([a-z_]+)"?\s*=\s*"(#[0-9a-fA-F]{6})"\s*$/)
        if (m) out[m[1]] = m[2].toLowerCase()
    })
    return out
}

function derive(theme) {
    var t = {}
    for (var k in fallback) t[k] = fallback[k]
    // Only take a theme that has the three roles everything is built from.
    if (theme && HEX.test(theme.background || '') && HEX.test(theme.foreground || '') && HEX.test(theme.accent || '')) {
        t = { background: theme.background, foreground: theme.foreground, accent: theme.accent }
        t.muted = HEX.test(theme.muted || '') ? theme.muted : mix(theme.background, theme.foreground, 0.55)
        t.magenta = HEX.test(theme.magenta || '') ? theme.magenta : theme.accent
        t.dark_foreground = HEX.test(theme.dark_foreground || '') ? theme.dark_foreground : mix(theme.foreground, t.muted, 0.4)
    }
    var bg = t.background, fg = t.foreground
    return {
        bg: bg,
        panel: mix(bg, fg, 0.04),
        tileFill: mix(bg, fg, 0.07),
        fg: fg,
        muted: t.muted,
        dim: mix(t.muted, bg, 0.3),
        soft: t.dark_foreground,
        option: mix(t.muted, fg, 0.2),
        line: mix(bg, fg, 0.1),
        border: mix(bg, fg, 0.18),
        tileBorder: mix(bg, fg, 0.13),
        shadow: mix(t.muted, t.magenta, 0.25),
        cyan: t.accent,
        pink: t.magenta,
        scrim: alpha(bg, 0.7),
        hover: alpha(fg, 0.06)
    }
}
