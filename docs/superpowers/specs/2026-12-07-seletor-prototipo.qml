// PROTÓTIPO DESCARTÁVEL do seletor em carrossel do Atelier. Não aplica nada.
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland
import QtQuick
import QtMultimedia
import QtQuick.Effects

ShellRoot {
  id: shell
  property var items: []

  FileView {
    path: Qt.resolvedUrl("items.json").toString().replace("file://", "")
    blockLoading: true
    onLoaded: shell.items = JSON.parse(text())
  }

  PanelWindow {
    id: win
    screen: Quickshell.screens.find(s => Hyprland.focusedMonitor && s.name === Hyprland.focusedMonitor.name) || Quickshell.screens[0]
    anchors { top: true; bottom: true; left: true; right: true }
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
    WlrLayershell.namespace: "atelier-carrossel-teste"

    readonly property int cardH: 430
    readonly property int bigW: Math.round(cardH * 16 / 9)
    readonly property int slimW: 96
    readonly property int gap: 10
    property bool shown: false
    Component.onCompleted: shown = true

    Rectangle { anchors.fill: parent; color: "#000000"; opacity: win.shown ? 0.35 : 0; Behavior on opacity { NumberAnimation { duration: 260 } } }
    MouseArea { anchors.fill: parent; onClicked: Qt.quit() }

    Item {
      id: stage
      anchors.verticalCenter: parent.verticalCenter
      width: parent.width; height: win.cardH + 70
      opacity: win.shown ? 1 : 0
      transform: Translate { x: win.shown ? 0 : 260; Behavior on x { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } } }
      Behavior on opacity { NumberAnimation { duration: 300 } }

      ListView {
        id: list
        anchors.fill: parent
        orientation: ListView.Horizontal
        spacing: win.gap
        model: shell.items
        focus: true
        clip: false
        cacheBuffer: 2000
        highlightRangeMode: ListView.StrictlyEnforceRange
        preferredHighlightBegin: (width - win.bigW) / 2
        preferredHighlightEnd: (width + win.bigW) / 2
        highlightMoveDuration: 380
        highlightMoveVelocity: -1
        boundsBehavior: Flickable.StopAtBounds
        Component.onCompleted: { const i = shell.items.findIndex(x => x.current); if (i >= 0) currentIndex = i }
        onCountChanged: { const i = shell.items.findIndex(x => x.current); if (i >= 0) positionViewAtIndex(i, ListView.Center); if (i >= 0) currentIndex = i }

        Keys.onLeftPressed: decrementCurrentIndex()
        Keys.onRightPressed: incrementCurrentIndex()
        Keys.onEscapePressed: Qt.quit()
        Keys.onReturnPressed: { console.log("[teste] escolhido:", shell.items[currentIndex].name); Qt.quit() }

        WheelHandler {
          property real acc: 0
          onWheel: e => { acc += e.angleDelta.y + e.angleDelta.x; while (acc <= -120) { list.incrementCurrentIndex(); acc += 120 } while (acc >= 120) { list.decrementCurrentIndex(); acc -= 120 } }
        }

        delegate: Item {
          id: card
          required property var modelData
          required property int index
          readonly property bool active: ListView.isCurrentItem
          width: active ? win.bigW : win.slimW
          height: list.height
          Behavior on width { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }

          Rectangle {
            id: frame
            y: 10; width: parent.width; height: win.cardH
            radius: 18; color: "#151515"
            border.width: 0
            scale: card.active ? 1.0 : 0.94
            Behavior on scale { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }

            Item {
              id: content
              anchors.fill: parent; anchors.margins: 0
              layer.enabled: true
              layer.effect: MultiEffect { maskEnabled: true; maskSource: roundMask; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 }

              Image {
                anchors.fill: parent
                source: "file://" + card.modelData.thumb
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                sourceSize.height: win.cardH
              }
              AnimatedImage {
                anchors.fill: parent
                visible: card.active && card.modelData.anim.endsWith(".gif")
                source: visible ? "file://" + card.modelData.anim : ""
                fillMode: Image.PreserveAspectCrop
                playing: visible
              }
              Loader {
                anchors.fill: parent
                active: card.active && card.modelData.anim !== "" && !card.modelData.anim.endsWith(".gif")
                sourceComponent: Video {
                  source: "file://" + card.modelData.anim
                  fillMode: VideoOutput.PreserveAspectCrop
                  muted: true; loops: MediaPlayer.Infinite; autoPlay: true
                }
              }
              Rectangle { anchors.fill: parent; color: "#000"; opacity: card.active ? 0 : 0.25; Behavior on opacity { NumberAnimation { duration: 380 } } }
            }

            Rectangle {
              id: roundMask
              anchors.fill: content; radius: frame.radius; visible: false; layer.enabled: true
            }
            Rectangle {
              anchors { right: parent.right; bottom: parent.bottom; margins: 8 }
              width: tag.implicitWidth + 10; height: tag.implicitHeight + 4; radius: 4
              color: "#cc000000"
              Text { id: tag; anchors.centerIn: parent; text: card.modelData.badge; color: "#f0f0f0"; font.pixelSize: 10; font.bold: true; font.family: "monospace" }
            }
            MouseArea { anchors.fill: parent; onClicked: { if (card.active) { console.log("[teste] escolhido:", card.modelData.name); Qt.quit() } else list.currentIndex = card.index } }
          }
        }
      }
    }

    Text {
      anchors.horizontalCenter: parent.horizontalCenter
      y: stage.y + stage.height + 4
      text: shell.items[list.currentIndex] ? shell.items[list.currentIndex].name : ""
      color: "#f2f2f2"; font.pixelSize: 20; style: Text.Outline; styleColor: "#80000000"
      opacity: win.shown ? 1 : 0
      Behavior on opacity { NumberAnimation { duration: 300 } }
    }
  }
}
