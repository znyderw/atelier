import QtQuick
import QtTest
import "../../packaging/panel-plugin/panelmodel.js" as PM
TestCase {
    name: 'PanelModel'
    function items() { return [
        {id: "a", kind: "Estático", favorite: false, search: "paisagem montanha"},
        {id: "b", kind: "Cena", favorite: true, search: "medieval castelo"},
        {id: "c", kind: "Vídeo", favorite: false, search: "chuva"},
        {id: "d", kind: "Cena", favorite: false, search: "espaço"}] }
    function ids(l) { return l.map(function(i) { return i.id }).join("") }
    function test_filter_by_tab() {
        compare(ids(PM.filterItems(items(), "todos", "")), "abcd")
        compare(ids(PM.filterItems(items(), "imagens", "")), "a")
        compare(ids(PM.filterItems(items(), "cenas", "")), "bd")
        compare(ids(PM.filterItems(items(), "vídeos", "")), "c")
        compare(ids(PM.filterItems(items(), "★", "")), "b")
    }
    function test_filter_query_in_tab() {
        compare(ids(PM.filterItems(items(), "cenas", "medi")), "b")
        compare(ids(PM.filterItems(items(), "cenas", "  MEDI ")), "b")
        compare(ids(PM.filterItems(items(), "imagens", "medi")), "")
    }
    function test_next_tab_wraps() {
        compare(PM.nextTab("★", 1), "todos")
        compare(PM.nextTab("todos", -1), "★")
        compare(PM.nextTab("todos", 1), "imagens")
    }
    function test_weight_text() {
        compare(PM.weightText({weight: {level: "pesado", vram_mib: 812}}), "pesado · 812 MiB")
        compare(PM.weightText({weight: null}), "")
        compare(PM.weightText({}), "")
    }
    function test_valid_index() {
        verify(PM.validIndex({version: 2, items: [], current: {}}))
        verify(!PM.validIndex({version: 1, items: [], categories: [], current: {}}))
        verify(!PM.validIndex({version: 2, items: {}, current: {}}))
        verify(!PM.validIndex(null)); verify(!PM.validIndex("x")); verify(!PM.validIndex(3))
    }
    function test_transient_status() {
        verify(PM.isTransientStatus("atualizando…")); verify(PM.isTransientStatus("índice ilegível; atualizando…"))
        verify(!PM.isTransientStatus("")); verify(!PM.isTransientStatus("erro: x")); verify(!PM.isTransientStatus("aplicando a…"))
    }
}
