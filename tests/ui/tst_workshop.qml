import QtQuick
import QtTest
import "../../ui/front" as Front
TestCase {
    name: 'FrontWorkshopView'
    when: windowShown
    width: 1000; height: 600
    QtObject { id: fakeSession; property var wallpapers: [{id: 'workshop:11', name: 'a', origin: 'Workshop', kind: 'Cena'}] }
    Front.WorkshopView { id: view; width: 1000; height: 600; session: fakeSession; app: QtObject { property var monitorNames: []; function canApply() { return true } } }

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
}
