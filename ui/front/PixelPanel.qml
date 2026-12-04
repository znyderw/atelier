import QtQuick

// Bordered window with a Silkscreen title bar and a hard offset shadow.
Item {
    id: panel
    property string title: ''
    property bool closable: false
    signal closed()
    default property alias content: body.data
    implicitHeight: bar.height + body.childrenRect.height + 4
    Rectangle { x: 6; y: 6; width: parent.width; height: parent.height; color: Style.shadow }
    Rectangle {
        anchors.fill: parent
        color: Style.panel
        border.width: 2; border.color: Style.fg
        Rectangle {
            id: bar
            x: 2; y: 2; width: parent.width - 4; height: 28; color: 'transparent'
            Text { anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter; text: panel.title.toUpperCase(); textFormat: Text.PlainText; color: Style.fg; font.family: Style.pixel; font.pixelSize: 10 }
            Text {
                anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                text: panel.closable && closeMouse.containsMouse ? '×' : '■'; color: Style.pink; font.pixelSize: panel.closable && closeMouse.containsMouse ? 16 : 10
                MouseArea { id: closeMouse; anchors.fill: parent; anchors.margins: -8; hoverEnabled: true; enabled: panel.closable; cursorShape: Qt.PointingHandCursor; onClicked: panel.closed() }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: Style.fg }
        }
        Item { id: body; x: 2; y: bar.y + bar.height; width: parent.width - 4; height: parent.height - y - 2 }
    }
}
