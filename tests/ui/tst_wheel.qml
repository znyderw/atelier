import QtQuick
import QtTest
import "../../ui/front" as Front

// QtTest's mouseWheel does not reach Flickables (not even a plain one), so
// these drive the handler's step logic directly. Each wheel notch must move the grid a full step, glide-merge fast notches,
// stop at the edges, and leave short content alone.
TestCase {
    name: 'FrontWheelScroll'
    when: windowShown
    width: 400; height: 400

    Flickable {
        id: flick
        width: 300; height: 400; contentHeight: 1000
        Front.WheelScroll { id: wheel; flick: flick; step: 240 }
    }
    Flickable {
        id: short_
        x: 300; width: 100; height: 400; contentHeight: 300
        Front.WheelScroll { id: shortWheel; flick: short_; step: 240 }
    }

    function init() { wheel.glide.stop(); flick.contentY = 0 }

    function test_one_notch_moves_one_step() {
        wheel.scrollBy(-240)
        tryCompare(flick, 'contentY', 240, 1000)
    }

    function test_fast_notches_add_up() {
        wheel.scrollBy(-240)
        wheel.scrollBy(-240)
        tryCompare(flick, 'contentY', 480, 1000)
    }

    function test_stops_at_the_end_and_the_top() {
        for (let i = 0; i < 6; ++i) wheel.scrollBy(-240)
        tryCompare(flick, 'contentY', 600, 1000)
        for (let j = 0; j < 6; ++j) wheel.scrollBy(240)
        tryCompare(flick, 'contentY', 0, 1000)
    }

    function test_touchpad_moves_by_its_own_pixels() {
        wheel.jumpBy(-50)
        compare(flick.contentY, 50)
        wheel.jumpBy(-5000)
        compare(flick.contentY, 600)
    }

    function test_short_content_does_not_move() {
        shortWheel.scrollBy(-240)
        wait(250)
        compare(short_.contentY, 0)
    }
}
