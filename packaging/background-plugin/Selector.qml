// Atelier carousel selector: the visual content only. The layer-shell window
// (Overlay, namespace atelier-selector) lives in Background.qml, inside a
// Loader that is inactive while the selector is closed.
import QtQuick
import QtMultimedia
import QtQuick.Effects
import "selector.js" as Sel

Item {
  id: selector

  property var items: []
  property int currentIndex: 0
  signal chosen(var item)
  signal dismissed()

  readonly property int cardH: 430
  readonly property int bigW: Math.round(cardH * 16 / 9)
  readonly property int slimW: 96
  readonly property int gap: 10
  readonly property int moveMs: 380
  property bool shown: false
  property real wheelAcc: 0

  readonly property var currentItem: items && currentIndex >= 0 && currentIndex < items.length ? items[currentIndex] : null

  function cardAt(i) { return list.itemAtIndex(i) }

  function select(i) {
    if (!items || items.length === 0) return
    currentIndex = Math.max(0, Math.min(items.length - 1, i))
  }

  function choose() {
    if (currentItem) chosen(currentItem)
  }

  focus: true
  Keys.onPressed: function(event) {
    switch (event.key) {
    case Qt.Key_Left: select(currentIndex - 1); break
    case Qt.Key_Right: select(currentIndex + 1); break
    case Qt.Key_Return:
    case Qt.Key_Enter: choose(); break
    case Qt.Key_Escape: dismissed(); break
    default: return
    }
    event.accepted = true
  }

  onCurrentIndexChanged: if (list.currentIndex !== currentIndex) list.currentIndex = currentIndex

  Component.onCompleted: {
    list.currentIndex = currentIndex
    list.positionViewAtIndex(currentIndex, ListView.Center)
    shown = true
    forceActiveFocus()
  }

  Rectangle {
    anchors.fill: parent
    color: "#000000"
    opacity: selector.shown ? 0.35 : 0
    Behavior on opacity { NumberAnimation { duration: 260 } }
  }

  // Click outside the cards closes without applying.
  MouseArea {
    anchors.fill: parent
    onClicked: selector.dismissed()
  }

  Item {
    id: stage
    anchors.verticalCenter: parent.verticalCenter
    width: parent.width
    height: selector.cardH + 70
    opacity: selector.shown ? 1 : 0
    transform: Translate {
      x: selector.shown ? 0 : 260
      Behavior on x { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
    }
    Behavior on opacity { NumberAnimation { duration: 300 } }

    ListView {
      id: list
      anchors.fill: parent
      orientation: ListView.Horizontal
      spacing: selector.gap
      model: selector.items
      keyNavigationEnabled: false
      clip: false
      cacheBuffer: 2000
      highlightRangeMode: ListView.StrictlyEnforceRange
      preferredHighlightBegin: (width - selector.bigW) / 2
      preferredHighlightEnd: (width + selector.bigW) / 2
      highlightMoveDuration: selector.moveMs
      highlightMoveVelocity: -1
      boundsBehavior: Flickable.StopAtBounds
      onCurrentIndexChanged: if (selector.currentIndex !== currentIndex) selector.currentIndex = currentIndex

      // Inside the ListView so it runs before the Flickable's own wheel handling;
      // both orientations (the default is vertical only).
      WheelHandler {
        orientation: Qt.Horizontal | Qt.Vertical
        onWheel: function(event) {
          var w = Sel.wheel(selector.wheelAcc, event.angleDelta.y + event.angleDelta.x)
          selector.wheelAcc = w.acc
          if (w.steps !== 0) selector.select(selector.currentIndex + w.steps)
        }
      }

      // The ListView spans the whole band and swallows presses, so every tap is
      // resolved here: on a card it selects/chooses, anywhere else it dismisses.
      TapHandler {
        onTapped: function(point) {
          // Declared inside the Flickable, so the handler's parent is its contentItem
          // and the point is already in content coordinates.
          var cx = point.position.x
          var cy = point.position.y
          var c = list.itemAt(cx, cy)
          if (c && cy >= c.y + 10 && cy <= c.y + 10 + selector.cardH) {
            if (c.active) selector.choose()
            else selector.select(c.index)
          } else {
            selector.dismissed()
          }
        }
      }

      delegate: Item {
        id: card
        required property var modelData
        required property int index
        readonly property bool active: ListView.isCurrentItem
        readonly property string anim: String(modelData.anim || "")
        width: active ? selector.bigW : selector.slimW
        height: list.height
        Behavior on width { NumberAnimation { duration: selector.moveMs; easing.type: Easing.OutCubic } }

        Rectangle {
          id: frame
          y: 10
          width: parent.width
          height: selector.cardH
          radius: 18
          color: "#151515"
          border.width: 0
          scale: card.active ? 1.0 : 0.94
          Behavior on scale { NumberAnimation { duration: selector.moveMs; easing.type: Easing.OutCubic } }

          Item {
            id: content
            anchors.fill: parent
            layer.enabled: true
            layer.effect: MultiEffect { maskEnabled: true; maskSource: roundMask; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 }

            Image {
              anchors.fill: parent
              source: Sel.fileUrl(card.modelData.thumb)
              fillMode: Image.PreserveAspectCrop
              asynchronous: true
              sourceSize.height: selector.cardH
            }
            AnimatedImage {
              objectName: "selectorGif"
              anchors.fill: parent
              visible: card.active && card.anim !== "" && !Sel.isVideo(card.anim)
              source: visible ? Sel.fileUrl(card.anim) : ""
              fillMode: Image.PreserveAspectCrop
              playing: visible
            }
            Loader {
              objectName: "selectorVideo"
              anchors.fill: parent
              active: card.active && Sel.isVideo(card.anim)
              sourceComponent: Video {
                source: Sel.fileUrl(card.anim)
                fillMode: VideoOutput.PreserveAspectCrop
                muted: true
                loops: MediaPlayer.Infinite
                autoPlay: true
              }
            }
            Rectangle {
              anchors.fill: parent
              color: "#000000"
              opacity: card.active ? 0 : 0.25
              Behavior on opacity { NumberAnimation { duration: selector.moveMs; easing.type: Easing.OutCubic } }
            }
          }

          Rectangle {
            id: roundMask
            anchors.fill: content
            radius: frame.radius
            visible: false
            layer.enabled: true
          }

          Rectangle {
            anchors { right: parent.right; bottom: parent.bottom; margins: 8 }
            width: tag.implicitWidth + 10
            height: tag.implicitHeight + 4
            radius: 4
            color: "#cc000000"
            Text {
              id: tag
              objectName: "selectorBadge"
              anchors.centerIn: parent
              text: Sel.badge(card.modelData.kind)
              color: "#f0f0f0"
              font.pixelSize: 10
              font.bold: true
              font.family: "monospace"
            }
          }

        }
      }
    }
  }

  Text {
    objectName: "selectorName"
    anchors.horizontalCenter: parent.horizontalCenter
    y: stage.y + stage.height + 4
    text: selector.currentItem ? String(selector.currentItem.name || "") : ""
    color: "#f2f2f2"
    font.pixelSize: 20
    style: Text.Outline
    styleColor: "#80000000"
    opacity: selector.shown ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 300 } }
  }
}
