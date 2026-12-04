import QtQuick
import QtTest
import "../../ui/front/palette.js" as Palette

TestCase {
    name: 'ThemePalette'

    function test_parses_theme_lines_and_ignores_the_rest() {
        let p = Palette.parseToml('"accent" = "#E48181"\nbackground = "#180e0e"\n# comment\n"name" = "x"\n"bad" = "#12"\n')
        compare(p.accent, '#e48181'); compare(p.background, '#180e0e')
        verify(!('name' in p)); verify(!('bad' in p))
    }

    function test_theme_roles_drive_the_palette() {
        let s = Palette.derive({ background: '#180e0e', foreground: '#ebe5e5', accent: '#e48181', muted: '#aa8d8d', magenta: '#e481da' })
        compare(s.bg, '#180e0e'); compare(s.fg, '#ebe5e5'); compare(s.cyan, '#e48181'); compare(s.pink, '#e481da'); compare(s.muted, '#aa8d8d')
        compare(s.scrim, '#b3180e0e')
    }

    function test_incomplete_theme_falls_back_to_the_atelier_look() {
        let s = Palette.derive({ background: '#ffffff' })
        compare(s.bg, '#0e0913'); compare(s.cyan, '#4ef6ff'); compare(s.pink, '#ff4fb8')
        compare(Palette.derive({}).fg, '#efe9f5')
    }

    function test_missing_optional_roles_are_derived() {
        let s = Palette.derive({ background: '#000000', foreground: '#ffffff', accent: '#00ff00' })
        compare(s.pink, '#00ff00')
        compare(s.muted, '#8c8c8c')
    }

    function test_light_theme_keeps_lines_between_bg_and_fg() {
        let s = Palette.derive({ background: '#ffffff', foreground: '#000000', accent: '#0055ff' })
        compare(s.line, '#e6e6e6')
    }
}
