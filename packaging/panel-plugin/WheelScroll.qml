import QtQuick

// Wheel scrolling for a Flickable: each mouse notch moves `step` pixels with a short
// glide, instead of Qt's default nudge. Touchpads keep their own pixel deltas.
// Put it inside the Flickable: WheelScroll { flick: myFlickable; step: 320 }
WheelHandler {
    id: root
    required property Flickable flick
    property real step: 320
    property real touchpadFactor: 2.5
    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
    target: null
    readonly property real maxY: flick ? Math.max(flick.originY, flick.originY + flick.contentHeight - flick.height) : 0
    property real goal: 0

    property NumberAnimation glide: NumberAnimation {
        target: root.flick; property: 'contentY'; duration: 130; easing.type: Easing.OutCubic
    }

    function scrollBy(dy) {
        if (!flick || flick.contentHeight <= flick.height) return
        var from = glide.running ? goal : flick.contentY
        goal = Math.max(flick.originY, Math.min(maxY, from - dy))
        glide.stop(); glide.to = goal; glide.start()
    }
    function jumpBy(dy) {
        glide.stop()
        flick.contentY = Math.max(flick.originY, Math.min(maxY, flick.contentY - dy))
    }

    onWheel: function(event) {
        // Wayland can hand a mouse wheel over with pixel deltas too; only a
        // touchpad (or a device with no notch data) scrolls by pixels.
        var touchpad = event.device && event.device.type === PointerDevice.TouchPad
        if ((touchpad || event.angleDelta.y === 0) && event.pixelDelta.y !== 0) jumpBy(event.pixelDelta.y * touchpadFactor)
        else scrollBy(event.angleDelta.y / 120 * step)
        event.accepted = true
    }
}
