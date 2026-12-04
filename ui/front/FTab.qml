import QtQuick

// Underlined text tab used in the top nav and the filter rows.
Item {
    id: tab
    property string text: ''
    property string count: ''
    property string number: ''
    property color numberColor: Style.pink
    property bool active: false
    property color accent: Style.accent
    property real size: 12
    signal clicked()
    width: row.width
    height: row.height + 8
    Row {
        id: row
        Text { visible: tab.number !== ''; text: tab.number + ' '; color: tab.numberColor; font.family: Style.mono; font.pixelSize: tab.size; textFormat: Text.PlainText }
        Text { text: tab.text; color: tab.active || mouse.containsMouse ? Style.fg : Style.muted; font.family: Style.mono; font.pixelSize: tab.size; textFormat: Text.PlainText }
        Text { visible: tab.count !== ''; text: ' ' + tab.count; color: Style.muted; opacity: 0.7; font.family: Style.mono; font.pixelSize: tab.size; textFormat: Text.PlainText }
    }
    Rectangle { anchors.top: row.bottom; anchors.topMargin: 5; width: row.width; height: 2; color: tab.accent; visible: tab.active }
    MouseArea { id: mouse; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: tab.clicked() }
}
