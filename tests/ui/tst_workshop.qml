import QtQuick
import QtTest
import "../../ui/front" as Front
TestCase {
    name: 'FrontWorkshopView'
    when: windowShown
    width: 1000; height: 600
    QtObject { id: fakeSession; property var wallpapers: [{id: 'workshop:11', name: 'a', origin: 'Workshop', kind: 'Cena'}] }
    Front.WorkshopView { id: view; width: 1000; height: 600; session: fakeSession; app: QtObject { property var monitorNames: []; function canApply() { return true } } }

    function init() { view.explorer = null; view.anime = false; view.loading = false; view.items = []; view.cursor = ''; fake.calls = [] }
    function test_state_of_item() {
        compare(view.stateOf({wid: '11'}), 'installed')
        compare(view.stateOf({wid: '12'}), '')
        view.pending = {'12': {kind: 'install', since: 0}}
        compare(view.stateOf({wid: '12'}), 'waiting')
        view.pending = {'11': {kind: 'remove', since: 0}}
        compare(view.stateOf({wid: '11'}), 'installed')
        view.pending = {}; view.expired = {'13': true}
        compare(view.stateOf({wid: '13'}), 'expired')
    }
    function test_without_explorer_nothing_loads() {
        view.reload()
        compare(view.loading, false)
        compare(view.items.length, 0)
    }

    QtObject {
        id: fake
        signal workshopResults(int id, var items, string cursor, int total, string code, string error)
        property var calls: []
        function searchWorkshop(id, sort, kind, text, cursor, anime) { calls = calls.concat([{id: id, cursor: cursor, anime: anime}]) }
    }
    function test_stale_results_are_ignored() {
        view.explorer = fake
        view.reload(); view.reload()
        compare(fake.calls.length, 2)
        var oldId = fake.calls[0].id, newId = fake.calls[1].id
        fake.workshopResults(oldId, [{id: 'ws:1', wid: '1', name: 'velho', kind: 'cena', tags: []}], 'c1', 1, '', '')
        compare(view.items.length, 0)
        compare(view.loading, true)
        fake.workshopResults(newId, [{id: 'ws:2', wid: '2', name: 'novo', kind: 'cena', tags: []}], 'c2', 1, '', '')
        compare(view.items.length, 1)
        compare(view.items[0].wid, '2')
        compare(view.cursor, 'c2')
        compare(view.loading, false)
        view.explorer = null
    }
    function test_anime_hidden_by_default() {
        view.explorer = fake; fake.calls = []
        view.anime = false; view.reload()
        compare(fake.calls[fake.calls.length - 1].anime, false)
        view.anime = true; view.reload()
        compare(fake.calls[fake.calls.length - 1].anime, true)
        view.anime = false; view.explorer = null
    }
}
