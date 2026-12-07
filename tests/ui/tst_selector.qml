import QtQuick
import QtTest
import "../../packaging/background-plugin/selector.js" as Sel
TestCase {
    name: 'SelectorLogic'
    function test_parse_index_invalid() {
        compare(Sel.parseIndex('x'), null); compare(Sel.parseIndex('{}'), null); compare(Sel.parseIndex('{"items":[]}'), null) }
    function test_parse_index_valid() {
        var r = Sel.parseIndex('{"items":[{"id":"a"}],"current":{"DP-1":"a"}}')
        compare(r.items.length, 1); compare(r.current["DP-1"], "a") }
    function test_parse_index_current_defaults() {
        var r = Sel.parseIndex('{"items":[{"id":"a"}]}'); compare(Object.keys(r.current).length, 0) }
    function test_start_index() {
        var items = [{id:'a'}, {id:'b'}]
        compare(Sel.startIndex(items, {'DP-1':'b'}, 'DP-1'), 1)
        compare(Sel.startIndex(items, {'DP-1':'b'}, 'HDMI-A-1'), 0)
        compare(Sel.startIndex(items, {'DP-1':'zzz'}, 'DP-1'), 0) }
    function test_badge() {
        compare(Sel.badge('Cena'), 'CENA'); compare(Sel.badge('Vídeo'), 'VID')
        compare(Sel.badge('Estático'), 'IMG'); compare(Sel.badge(undefined), 'IMG') }
    function test_wheel_single_steps() {
        var w = Sel.wheel(0, -120); compare(w.steps, 1); compare(w.acc, 0)
        w = Sel.wheel(0, 120); compare(w.steps, -1); compare(w.acc, 0) }
    function test_wheel_accumulates() {
        var w = { steps: 0, acc: 0 }
        for (var i = 0; i < 7; i++) { w = Sel.wheel(w.acc, -15); compare(w.steps, 0) }
        w = Sel.wheel(w.acc, -15); compare(w.steps, 1); compare(w.acc, 0) }
    function test_wheel_multi_step_remainder() {
        var w = Sel.wheel(0, -250); compare(w.steps, 2); compare(w.acc, -10) }
    function test_apply_command() {
        var c = Sel.applyCommand('/x/atelier-cli', 'workshop:1', 'DP-1')
        compare(c.length, 5); compare(c[0], '/x/atelier-cli'); compare(c[1], 'apply')
        compare(c[2], 'workshop:1'); compare(c[3], '--monitor'); compare(c[4], 'DP-1') }
    function test_should_apply() {
        verify(!Sel.shouldApply({id:'a'}, {'DP-1':'a'}, 'DP-1'))
        verify(Sel.shouldApply({id:'a'}, {'DP-1':'a'}, 'HDMI-A-1')) }
    function test_is_video() {
        verify(!Sel.isVideo('/a/b.GIF')); verify(Sel.isVideo('/a/v.mp4'))
        verify(!Sel.isVideo('')); verify(!Sel.isVideo('/a/b.gif')) }
    function test_file_url() {
        compare(Sel.fileUrl('/a b/c#1?.png'), 'file:///a%20b/c%231%3F.png')
        compare(Sel.fileUrl('/x/100%.gif'), 'file:///x/100%25.gif')
        compare(Sel.fileUrl(''), '')
        compare(Sel.fileUrl(undefined), '')
    }
}
