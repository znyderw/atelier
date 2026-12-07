import QtQuick
import QtTest
import "../../ui/front/pending.js" as P
TestCase {
    name: 'Pending'
    function test_install_resolves_when_present() {
        var p = P.add({}, '1', 'install', 0), r = P.settle(p, {'1': true}, 1000, P.WINDOW_MS)
        compare(Object.keys(r.pending).length, 0); compare(r.expired.length, 0)
    }
    function test_remove_resolves_when_absent() {
        var p = P.add({}, '2', 'remove', 0), r = P.settle(p, {}, 1000, P.WINDOW_MS)
        compare(Object.keys(r.pending).length, 0); compare(r.expired.length, 0)
    }
    function test_remove_stays_while_present() {
        var p = P.add({}, '2', 'remove', 0), r = P.settle(p, {'2': true}, 1000, P.WINDOW_MS)
        compare(Object.keys(r.pending).length, 1)
    }
    function test_expires_after_window() {
        var p = P.add({}, '3', 'install', 0), r = P.settle(p, {}, P.WINDOW_MS + 1, P.WINDOW_MS)
        compare(Object.keys(r.pending).length, 0); compare(r.expired, ['3'])
        r = P.settle(p, {}, P.WINDOW_MS - 1, P.WINDOW_MS)
        compare(Object.keys(r.pending).length, 1); compare(r.expired.length, 0)
    }
    function test_add_does_not_mutate() {
        var p = {}, q = P.add(p, '4', 'install', 5)
        compare(Object.keys(p).length, 0); compare(q['4'].kind, 'install'); compare(q['4'].since, 5)
    }
}
