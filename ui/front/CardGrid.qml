import QtQuick

// Grid of equal 16:9 cards. Columns come from the width and a minimum card
// width, so opening the details window drops a column instead of shrinking cards.
Item {
    id: root
    property var items: []
    property real minCardWidth: 300
    property real gap: 14
    property string selectedId: ''
    property bool remote: false
    property var favorites: ({})
    property color accent: Style.accent
    property var badgeFor: function(item) { return '' }
    property var badgeRightFor: function(item) { return '' }
    property var resolve: function(source) { return source }
    signal picked(var item)
    signal context(var item)

    readonly property var layout: compute(width, items.length, minCardWidth, gap)
    implicitHeight: layout.height

    function compute(width, count, minWidth, gap) {
        if (width <= 0 || count <= 0) return { columns: 1, w: 0, h: 0, height: 0 }
        var columns = Math.max(1, Math.floor((width + gap) / (minWidth + gap)))
        var w = Math.floor((width - gap * (columns - 1)) / columns)
        var h = Math.round(w * 9 / 16)
        var rows = Math.ceil(count / columns)
        return { columns: columns, w: w, h: h, height: rows * h + (rows - 1) * gap }
    }

    Repeater {
        model: root.items
        delegate: Tile {
            required property var modelData
            required property int index
            x: (index % root.layout.columns) * (root.layout.w + root.gap)
            y: Math.floor(index / root.layout.columns) * (root.layout.h + root.gap)
            width: root.layout.w; height: root.layout.h
            source: root.resolve(modelData.thumb || modelData.image || '')
            name: modelData.name || ''
            badge: root.badgeFor(modelData)
            badgeRight: root.badgeRightFor(modelData)
            remote: root.remote
            favorite: !!root.favorites[modelData.id]
            selected: root.selectedId === modelData.id
            accent: root.accent
            onClicked: root.picked(modelData)
            onRightClicked: root.context(modelData)
        }
    }
}
