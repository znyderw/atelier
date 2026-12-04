import QtQuick
import QtTest
import "../../ui/front" as Front
TestCase {
    name: 'FrontCardGrid'
    when: windowShown
    width: 1400; height: 800
    Front.CardGrid { id: grid; width: 1382; minCardWidth: 300; gap: 14 }

    function test_full_window_fits_four_equal_cards() {
        let l = grid.compute(1382, 10, 300, 14)
        compare(l.columns, 4)
        verify(l.w >= 300)
        compare(l.h, Math.round(l.w * 9 / 16))
        verify(l.columns * l.w + (l.columns - 1) * 14 <= 1382)
        compare(l.height, 3 * l.h + 2 * 14)
    }

    function test_details_open_drops_a_column_but_keeps_card_size() {
        let wide = grid.compute(1382, 10, 300, 14), narrow = grid.compute(1012, 10, 300, 14)
        compare(narrow.columns, 3)
        verify(narrow.w >= 300)
        verify(Math.abs(narrow.w - wide.w) < 40)
    }

    function test_narrow_and_empty() {
        compare(grid.compute(200, 3, 300, 14).columns, 1)
        compare(grid.compute(1382, 0, 300, 14).height, 0)
        compare(grid.compute(0, 5, 300, 14).height, 0)
    }

    function test_cards_are_placed_on_the_grid() {
        grid.items = [{ id: 'a', image: '' }, { id: 'b', image: '' }, { id: 'c', image: '' }, { id: 'd', image: '' }, { id: 'e', image: '' }]
        wait(50)
        let l = grid.layout
        compare(grid.implicitHeight, 2 * l.h + 14)
    }
}
