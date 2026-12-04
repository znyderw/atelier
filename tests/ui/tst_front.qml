import QtQuick
import QtTest
import "../../ui/front" as Front
TestCase {
    name: 'FrontJustified'
    when: windowShown
    width: 1000; height: 800
    Front.Justified { id: grid; width: 1000; rowHeight: 200; gap: 14 }

    function items(ars) { return ars.map((ar, i) => ({ id: 'w' + i, ar: ar, image: '' })) }

    function test_full_rows_fill_the_width() {
        let layout = grid.compute(1000, items([1.78, 1.78, 1.78, 1.5, 1.5]), {}, 200, 14)
        // First row closes once its natural width reaches 1000.
        let row = layout.list.filter(b => b.y === 0)
        compare(row.length, 3)
        let last = row[row.length - 1]
        compare(last.x + last.w, 1000)
        verify(row.every(b => b.h === row[0].h))
    }

    function test_last_row_keeps_natural_height() {
        let layout = grid.compute(1000, items([1.78, 1.78, 1.78, 1.5]), {}, 200, 14)
        let tail = layout.list[3]
        compare(tail.h, 200)
        compare(tail.w, 300)
        compare(layout.height, tail.y + tail.h)
    }

    function test_extreme_ratios_are_clamped_and_unknown_use_default() {
        let layout = grid.compute(1000, [{ id: 'a', ar: 40 }, { id: 'b' }], {}, 200, 14)
        verify(layout.list[0].w <= 1000)
        let learned = grid.compute(1000, [{ id: 'b' }], { b: 1 }, 200, 14)
        compare(learned.list[0].w, 200)
    }

    function test_empty_and_zero_width() {
        compare(grid.compute(0, items([1.5]), {}, 200, 14).list.length, 0)
        compare(grid.compute(1000, [], {}, 200, 14).height, 0)
    }
}
