import QtQuick

// Justified rows like the design's flex layout: each row is scaled to fill the
// width, the last row keeps its natural height. Items may carry `ar`; local
// thumbnails report their ratio after loading and the rows settle once.
Item {
    id: root
    property var items: []
    property real rowHeight: 200
    property real gap: 14
    property string selectedId: ''
    property var favorites: ({})
    property color accent: Style.accent
    property var badgeFor: function(item) { return '' }
    property var badgeRightFor: function(item) { return '' }
    property var resolve: function(source) { return source }
    property var ratios: ({})
    property var pending: ({})
    signal picked(var item)
    signal context(var item)

    readonly property var layout: compute(width, items, ratios, rowHeight, gap)
    implicitHeight: layout.height

    function ratioOf(item, known) {
        var ar = item.ar > 0 ? item.ar : (known[item.id] || 1.6)
        return Math.max(0.5, Math.min(3, ar))
    }
    function compute(width, items, ratios, height, gap) {
        var list = [], row = [], sum = 0, y = 0
        if (width <= 0) return { list: list, height: 0 }
        function flush(last) {
            if (!row.length) return
            var avail = width - gap * (row.length - 1)
            var scale = last ? Math.min(1, avail / sum) : avail / sum
            var h = Math.round(height * scale), x = 0
            for (var i = 0; i < row.length; ++i) {
                var w = i === row.length - 1 && !last ? width - x : Math.round(row[i] * height * scale)
                list.push({ x: x, y: y, w: w, h: h })
                x += w + gap
            }
            y += h + gap; row = []; sum = 0
        }
        for (var i = 0; i < items.length; ++i) {
            var ar = ratioOf(items[i], ratios || {})
            row.push(ar); sum += ar * height
            if (sum + gap * (row.length - 1) >= width) flush(false)
        }
        flush(true)
        return { list: list, height: Math.max(0, y - gap) }
    }
    function learn(id, ar) {
        if (!(ar > 0) || Math.abs((ratios[id] || 0) - ar) < 0.02) return
        pending[id] = ar
        settle.restart()
    }
    Timer { id: settle; interval: 150; onTriggered: { root.ratios = Object.assign({}, root.ratios, root.pending); root.pending = {} } }

    Repeater {
        model: root.items
        delegate: Tile {
            required property var modelData
            required property int index
            readonly property var box: root.layout.list[index] || ({ x: 0, y: 0, w: 0, h: 0 })
            x: box.x; y: box.y; width: box.w; height: box.h
            source: root.resolve(modelData.thumb || modelData.image || '')
            name: modelData.name || ''
            badge: root.badgeFor(modelData)
            badgeRight: root.badgeRightFor(modelData)
            favorite: !!root.favorites[modelData.id]
            selected: root.selectedId === modelData.id
            accent: root.accent
            onClicked: root.picked(modelData)
            onRightClicked: root.context(modelData)
            onRatio: function(value) { if (!(modelData.ar > 0)) root.learn(modelData.id, value) }
        }
    }
}
