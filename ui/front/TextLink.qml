import QtQuick

Text {
    id: link
    signal clicked()
    property color lineColor: '#6a5a7a'
    color: Style.fg
    font.family: Style.mono
    font.pixelSize: 12
    textFormat: Text.PlainText
    opacity: enabled ? 1 : 0.4
    Rectangle { anchors.top: parent.bottom; anchors.topMargin: 1; width: parent.width; height: 1; color: link.lineColor }
    MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; enabled: link.enabled; onClicked: link.clicked() }
}
