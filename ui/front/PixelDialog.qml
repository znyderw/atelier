import QtQuick
import QtQuick.Controls.Basic

// Confirmation or name prompt in the pixel-window style.
Popup {
    id: dialog
    property string title: ''
    property string message: ''
    property string okText: 'OK'
    property bool askName: false
    property alias name: field.text
    signal accepted()
    modal: true
    focus: true
    anchors.centerIn: Overlay.overlay
    width: 440
    padding: 0
    background: Item {}
    Overlay.modal: Rectangle { color: '#b00e0913' }
    onOpened: if (askName) { field.forceActiveFocus(); field.selectAll() }
    function accept() { if (askName && !field.text.trim()) return; close(); accepted() }
    contentItem: PixelPanel {
        title: dialog.title
        closable: true
        onClosed: dialog.close()
        implicitHeight: 30 + column.implicitHeight + 32
        Column {
            id: column
            x: 16; y: 16; width: parent.width - 32; spacing: 16
            Text { width: parent.width; visible: dialog.message !== ''; text: dialog.message; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: Style.soft; font.family: Style.sans; font.pixelSize: 14; lineHeight: 1.3 }
            TextField {
                id: field
                visible: dialog.askName
                width: parent.width; height: 34; maximumLength: 60
                color: Style.fg; font.family: Style.sans; font.pixelSize: 14
                placeholderText: 'nome'; placeholderTextColor: Style.dim
                background: Rectangle { color: 'transparent'; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: field.activeFocus ? Style.accent : Style.border } }
                onAccepted: dialog.accept()
            }
            Row {
                spacing: 12; layoutDirection: Qt.RightToLeft; width: parent.width
                PixelButton { text: dialog.okText; width: Math.max(120, implicitWidth); onClicked: dialog.accept() }
                PixelButton { text: 'Cancelar'; primary: false; onClicked: dialog.close() }
            }
        }
    }
}
