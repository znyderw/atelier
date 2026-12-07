import QtQuick
import QtTest
import "../../packaging/background-plugin" as Bg

Item {
    id: host
    width: 1600; height: 900

    Bg.Selector {
        id: sel
        anchors.fill: parent
        items: [
            { id: 'a', name: 'Alfa', kind: 'Vídeo', thumb: '/nonexistent/a.png', anim: '' },
            { id: 'b', name: 'Beta', kind: 'Cena', thumb: '/nonexistent/b.png', anim: '/nonexistent/b.mp4' },
            { id: 'c', name: 'Gama', kind: 'Estático', thumb: '/nonexistent/c.png', anim: '' }
        ]
        currentIndex: 1
    }

    SignalSpy { id: chosenSpy; target: sel; signalName: 'chosen' }
    SignalSpy { id: dismissedSpy; target: sel; signalName: 'dismissed' }

    TestCase {
        name: 'SelectorView'
        when: windowShown

        function init() {
            sel.currentIndex = 1
            sel.forceActiveFocus()
            chosenSpy.clear(); dismissedSpy.clear()
        }

        function activeVideos() {
            var n = 0
            for (var i = 0; i < sel.items.length; i++) {
                var card = sel.cardAt(i)
                var v = card ? findChild(card, 'selectorVideo') : null
                if (v && v.item !== null) n++
            }
            return n
        }

        function activeGifs() {
            var n = 0
            for (var i = 0; i < sel.items.length; i++) {
                var card = sel.cardAt(i)
                var g = card ? findChild(card, 'selectorGif') : null
                if (g && g.visible) n++
            }
            return n
        }

        function test_arrows_move_and_clamp() {
            keyClick(Qt.Key_Right); compare(sel.currentIndex, 2)
            keyClick(Qt.Key_Right); compare(sel.currentIndex, 2)
            keyClick(Qt.Key_Left); keyClick(Qt.Key_Left); compare(sel.currentIndex, 0)
            keyClick(Qt.Key_Left); compare(sel.currentIndex, 0)
        }

        function test_return_chooses_current() {
            keyClick(Qt.Key_Right)
            keyClick(Qt.Key_Return)
            compare(chosenSpy.count, 1)
            compare(chosenSpy.signalArguments[0][0].id, 'c')
            compare(dismissedSpy.count, 0)
        }

        function test_escape_dismisses() {
            keyClick(Qt.Key_Escape)
            compare(dismissedSpy.count, 1)
            compare(chosenSpy.count, 0)
        }

        function test_name_follows_current() {
            var name = findChild(sel, 'selectorName')
            verify(name)
            compare(name.text, 'Beta')
            keyClick(Qt.Key_Left)
            compare(name.text, 'Alfa')
        }

        function test_badge_of_video_item() {
            var card = sel.cardAt(0)
            verify(card)
            compare(findChild(card, 'selectorBadge').text, 'VID')
            compare(findChild(sel.cardAt(1), 'selectorBadge').text, 'CENA')
            compare(findChild(sel.cardAt(2), 'selectorBadge').text, 'IMG')
        }

        function test_only_middle_card_plays_video() {
            tryCompare(sel, 'currentIndex', 1)
            compare(activeVideos(), 1)
            compare(activeGifs(), 0)
            keyClick(Qt.Key_Right)
            compare(activeVideos(), 0)
            compare(activeGifs(), 0)
        }

        function test_wheel_steps() {
            mouseWheel(sel, 800, 450, 0, -120)
            compare(sel.currentIndex, 2)
            mouseWheel(sel, 800, 450, 0, 120)
            compare(sel.currentIndex, 1)
        }

        function test_one_step_per_wheel_click() {
            sel.currentIndex = 0
            mouseWheel(sel, 800, 450, 0, -120)
            compare(sel.currentIndex, 1)
            sel.currentIndex = 0
            mouseWheel(sel, 800, 450, -120, 0)
            compare(sel.currentIndex, 1)
        }

        function test_horizontal_wheel_over_cards() {
            mouseWheel(sel, 800, 450, -120, 0)
            compare(sel.currentIndex, 2)
            mouseWheel(sel, 800, 450, 120, 0)
            compare(sel.currentIndex, 1)
        }

        function test_gif_on_center_card() {
            var old = sel.items
            sel.items = [
                { id: 'a', name: 'Alfa', kind: 'Estático', thumb: '/nonexistent/a.png', anim: '' },
                { id: 'g', name: 'Gif', kind: 'Cena', thumb: '/nonexistent/g.png', anim: '/nonexistent/g.gif' }
            ]
            sel.currentIndex = 1
            tryCompare(sel, 'currentIndex', 1)
            compare(activeGifs(), 1)
            compare(activeVideos(), 0)
            keyClick(Qt.Key_Left)
            compare(activeGifs(), 0)
            sel.items = old
        }
    
        function test_click_empty_space_dismisses() {
            sel.currentIndex = 0
            tryCompare(sel, 'currentIndex', 0)
            wait(600)
            mouseClick(sel, 20, 450)
            compare(dismissedSpy.count, 1)
            compare(chosenSpy.count, 0)
        }

        function test_click_outside_band_dismisses() {
            mouseClick(sel, 800, 20)
            compare(dismissedSpy.count, 1)
        }

        function test_click_side_card_selects_without_dismiss() {
            wait(600)
            var c = sel.cardAt(2)
            var p = c.mapToItem(sel, c.width / 2, 200)
            mouseClick(sel, p.x, p.y)
            compare(sel.currentIndex, 2)
            compare(dismissedSpy.count, 0)
            compare(chosenSpy.count, 0)
        }

        function test_click_center_card_chooses() {
            wait(600)
            mouseClick(sel, 800, 450)
            compare(chosenSpy.count, 1)
            compare(dismissedSpy.count, 0)
        }
    }
}
