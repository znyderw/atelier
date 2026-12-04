import QtQuick

// One wallpaper in the justified grid. Reports the image ratio once it loads.
Item {
    id: tile
    property url source
    property string badge: ''
    property string badgeRight: ''
    property string name: ''
    property bool selected: false
    property bool favorite: false
    property color accent: Style.accent
    signal clicked()
    signal rightClicked()
    signal ratio(real value)

    Rectangle {
        anchors.fill: parent; anchors.margins: -4
        color: 'transparent'; border.width: 2
        border.color: tile.selected ? tile.accent : Style.cyan
        visible: tile.selected || mouse.containsMouse
    }
    Rectangle {
        anchors.fill: parent
        color: '#1a1124'; border.width: 1; border.color: Style.tileBorder; clip: true
        Image {
            id: picture
            anchors.fill: parent; anchors.margins: 1
            source: tile.source
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            sourceSize.height: 260
            onStatusChanged: if (status === Image.Ready && implicitHeight > 0) tile.ratio(implicitWidth / implicitHeight)
        }
        Rectangle {
            visible: tile.badge !== ''
            x: 6; y: 6; width: badgeText.implicitWidth + 10; height: badgeText.implicitHeight + 2
            color: '#b30e0913'
            Text { id: badgeText; anchors.centerIn: parent; text: tile.badge; textFormat: Text.PlainText; color: '#ffffffee'; font.family: Style.mono; font.pixelSize: 11 }
        }
        Rectangle {
            visible: tile.badgeRight !== ''
            anchors.right: parent.right; anchors.rightMargin: 8; y: 6
            width: rightText.implicitWidth + 12; height: rightText.implicitHeight + 2; color: Style.cyan
            Text { id: rightText; anchors.centerIn: parent; text: tile.badgeRight; textFormat: Text.PlainText; color: Style.bg; font.family: Style.mono; font.pixelSize: 11 }
        }
        Text {
            visible: tile.favorite && tile.badgeRight === ''
            anchors.right: parent.right; anchors.rightMargin: 8; y: 4
            text: '★'; color: Style.pink; font.pixelSize: 13; style: Text.Raised; styleColor: '#a0000000'
        }
        Rectangle {
            visible: mouse.containsMouse && tile.name !== ''
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 8
            height: nameText.implicitHeight + 10; color: Style.bg; border.width: 1; border.color: Style.fg
            Text { id: nameText; anchors.fill: parent; anchors.leftMargin: 8; anchors.rightMargin: 8; verticalAlignment: Text.AlignVCenter; text: tile.name; textFormat: Text.PlainText; elide: Text.ElideRight; color: Style.fg; font.family: Style.sans; font.pixelSize: 13; font.weight: Font.Medium }
        }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: function(event) { if (event.button === Qt.RightButton) tile.rightClicked(); else tile.clicked() }
    }
}
