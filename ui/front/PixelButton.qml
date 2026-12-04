import QtQuick

// Primary: filled accent with hard pink shadow. Secondary: outlined.
Item {
    id: button
    property string text: ''
    property bool primary: true
    property color fill: Style.accent
    signal clicked()
    implicitHeight: 42
    implicitWidth: label.implicitWidth + 28
    opacity: enabled ? 1 : 0.45
    Rectangle { visible: button.primary; x: 3; y: 3; width: parent.width; height: parent.height; color: Style.pink }
    Rectangle {
        id: face
        width: parent.width; height: parent.height
        x: mouse.pressed ? 2 : 0; y: mouse.pressed ? 2 : 0
        color: button.primary ? button.fill : (mouse.containsMouse ? Style.hover : 'transparent')
        border.width: button.primary ? 2 : 1
        border.color: Style.fg
        Text {
            id: label
            anchors.centerIn: parent
            text: button.text
            textFormat: Text.PlainText
            color: button.primary ? Style.bg : Style.fg
            font.family: button.primary ? Style.pixel : Style.sans
            font.weight: button.primary ? Font.Bold : Font.Normal
            font.pixelSize: button.primary ? 12 : 13
        }
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; enabled: button.enabled; onClicked: button.clicked() }
}
