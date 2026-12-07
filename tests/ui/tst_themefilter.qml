import QtQuick
import QtTest
import "../../ui/front/themefilter.js" as Filter
TestCase {
    name: 'ThemeFilter'
    readonly property var items: [{folder: 'batroun', name: 'Batroun'}, {folder: 'nord-x', name: 'Nordic Lights'}, {folder: 'gruv', name: 'Gruvbox'}]
    function test_query_matches_name_and_folder_casefolded() {
        compare(Filter.filterThemes(items, 'BAT ').map(i => i.folder), ['batroun'])
        compare(Filter.filterThemes(items, 'nord-X').map(i => i.folder), ['nord-x'])
        compare(Filter.filterThemes(items, 'LIGHTS').map(i => i.folder), ['nord-x'])
        compare(Filter.filterThemes(items, 'zzz').length, 0)
    }
    function test_empty_query_keeps_order() {
        compare(Filter.filterThemes(items, '').map(i => i.folder), ['batroun', 'nord-x', 'gruv'])
        compare(Filter.filterThemes(items, '   ').length, 3)
        compare(Filter.filterThemes(null, 'a').length, 0)
    }
}
