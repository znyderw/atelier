import QtQuick
import QtQuick.Controls.Basic

Menu {
    id: menu
    padding: 2
    background: Rectangle { implicitWidth: 230; color: Style.panel; border.width: 1; border.color: Style.fg }
    delegate: MenuItem {
        id: entry
        visible: text !== ''
        enabled: text !== ''
        implicitHeight: visible ? 32 : 0
        contentItem: Text {
            leftPadding: 10
            text: entry.text; textFormat: Text.PlainText
            verticalAlignment: Text.AlignVCenter
            color: !entry.enabled ? Style.dim : entry.highlighted ? Style.bg : Style.fg
            font.family: Style.mono; font.pixelSize: 12
        }
        background: Rectangle { color: entry.highlighted && entry.enabled ? Style.accent : 'transparent' }
    }
}
