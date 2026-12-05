import QtQuick
import QtQuick.Controls.Basic
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui
import "palette.js" as Palette
import "panelmodel.js" as Model

// Atelier bar panel. Reads ~/.cache/atelier/index.json (index v2), written
// by atelier-cli reindex; applying runs atelier-cli apply. Visual from the Atelier app.
Panel {
  id: root
  moduleName: "io.github.znyderw.atelier"
  ipcTarget: "io.github.znyderw.atelier"
  manageIpc: false

  property var anchorItem: null
  property var hostWidget: null
  readonly property var barIdentity: hostWidget || root

  readonly property string home: Quickshell.env("HOME")
  readonly property string helper: home + "/Projects/omarchy-wallpaper-manager/atelier-cli"
  readonly property string indexPath: home + "/.cache/atelier/index.json"

  // ---- Atelier palette and type ----
  // Colors follow the active Omarchy theme, read from its colors.toml with
  // the same rules as the app (palette.js); the fixed Atelier look is the fallback.
  property var themeRoles: ({})
  readonly property var pal: Palette.derive(themeRoles)
  readonly property color cBg: pal.bg
  readonly property color cPanel: pal.panel
  readonly property color cFg: pal.fg
  readonly property color cMuted: pal.muted
  readonly property color cDim: pal.dim
  readonly property color cLine: pal.line
  readonly property color cBorder: pal.border
  readonly property color cTile: pal.tileBorder
  readonly property color cCyan: pal.cyan
  readonly property color cPink: pal.pink
  readonly property color cScrim: pal.scrim
  FileView {
    path: root.home + "/.local/state/omarchy/current/theme/colors.toml"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: root.themeRoles = Palette.parseToml(text())
    onLoadFailed: root.themeRoles = ({})
  }
  FontLoader { id: fSans; source: Qt.resolvedUrl("fonts/SchibstedGrotesk.woff2") }
  FontLoader { id: fPixel; source: Qt.resolvedUrl("fonts/Silkscreen-Regular.woff2") }
  FontLoader { id: fPixelBold; source: Qt.resolvedUrl("fonts/Silkscreen-Bold.woff2") }
  FontLoader { id: fMono; source: Qt.resolvedUrl("fonts/IBMPlexMono-Regular.woff2") }
  readonly property string sans: fSans.status === FontLoader.Ready ? fSans.font.family : "sans-serif"
  readonly property string pixel: fPixel.status === FontLoader.Ready ? fPixel.font.family : "monospace"
  readonly property string mono: fMono.status === FontLoader.Ready ? fMono.font.family : "monospace"

  // ---- state ----
  property var index: ({ items: [], current: {}, generated: 0 })
  property string tab: "todos"
  property string query: ""
  property bool reindexTried: false
  property int cursor: 0
  property string monitor: ""
  property string status: ""
  readonly property var monitors: Object.keys(index.current || {}).sort()
  readonly property string screenName: {
    var w = anchorItem && anchorItem.QsWindow ? anchorItem.QsWindow.window : null
    return w && w.screen ? w.screen.name : ""
  }
  readonly property var currentItem: itemById((index.current || {})[monitor] || "")
  readonly property var shown: Model.filterItems(index.items, tab, query)

  function itemById(id) { return id ? index.items.find(function(i) { return i.id === id }) || null : null }
  function fileUrl(path) { return path ? "file://" + encodeURI(path).replace(/#/g, "%23") : "" }
  function kindLabel(item) { return !item ? "" : item.kind === "Cena" ? "cena" : item.kind === "Vídeo" ? "vídeo" : "imagem" }
  function useLine(item) { var w = Model.weightText(item); return kindLabel(item) + (w ? " · " + w : "") }
  function badgeText(item) {
    var w = item.weight ? item.weight.level : ""
    if (item.kind === "Estático") return w ? kindLabel(item) + " · " + w : ""
    return "▶ " + kindLabel(item) + (w ? " · " + w : "")
  }
  function setTab(t) { tab = t; cursor = 0; if (ui()) ui().gridView.positionViewAtBeginning() }
  function cycleTab(step) { setTab(Model.nextTab(tab, step)) }
  function retryReindex(msg) {
    if (reindexTried) { status = "erro: índice inválido; rode atelier-cli reindex."; return }
    reindexTried = true; status = msg; refresh()
  }

  function parse(text) {
    if (!text || text.length > 5000000) return
    try {
      var doc = JSON.parse(text)
      if (!Model.validIndex(doc)) { retryReindex("atualizando…"); return }
      if (Model.isTransientStatus(status)) status = ""
      index = doc
      if (!monitor || !(monitor in (doc.current || {}))) monitor = (screenName in (doc.current || {})) ? screenName : (Object.keys(doc.current || {})[0] || "")
    } catch (e) { retryReindex("índice ilegível; atualizando…") }
  }
  function refresh() { if (!indexProc.running) indexProc.running = true }

  function open() {
    setTab("todos"); query = ""; status = ""; reindexTried = false
    if (ui()) ui().searchField.text = ""
    if (screenName && (screenName in (index.current || {}))) monitor = screenName
    root.controller.show()
    indexFile.reload()
    if (!index.generated || Date.now() / 1000 - index.generated > 300) refresh()
  }
  function ui() { return panel.loadedContent }
  function close() { if (ui()) ui().searchField.text = ""; root.controller.hide() }
  function toggle() { root.opened ? root.close() : root.open() }

  function applyItem(item) {
    if (!item || !monitor || applyProc.running) return
    status = "aplicando " + item.name + "…"
    var next = Object.assign({}, index.current); next[monitor] = item.id
    index = Object.assign({}, index, { current: next })
    applyProc.command = [root.helper, "apply", item.id, "--monitor", monitor]
    applyProc.running = true
  }
  function randomFrom(pool) { if (pool.length) applyItem(pool[Math.floor(Math.random() * pool.length)]) }
  function randomHere() { randomFrom(shown) }
  function randomAll() { randomFrom(index.items) }
  function activate() {
    applyItem(shown[cursor])
  }
  function back() {
    var u = ui()
    if (u && (u.searchField.activeFocus || query !== "")) { u.searchField.text = ""; u.forceActiveFocus(); cursor = 0; return }
    close()
  }
  function move(dx, dy) {
    if (!shown.length) return
    cursor = Math.max(0, Math.min(shown.length - 1, cursor + dx + dy * 3))
    if (ui()) ui().gridView.positionViewAtIndex(cursor, GridView.Contain)
  }

  FileView {
    id: indexFile
    path: root.indexPath
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: root.parse(text())
    onLoadFailed: root.retryReindex("atualizando…")
  }
  Process {
    id: indexProc
    command: [root.helper, "reindex"]
    onExited: function(code) { if (code === 0) { indexFile.reload(); if (Model.isTransientStatus(root.status)) root.status = "" } else root.status = "não consegui ler a biblioteca do Atelier." }
  }
  Process {
    id: applyProc
    stderr: StdioCollector { id: applyErr }
    onExited: function(code) {
      root.status = code === 0 ? "" : ("erro: " + String(applyErr.text || "").trim().slice(0, 160))
      indexFile.reload()
    }
  }

  ShellIpc {
    target: root.ipcTarget
    function open(): void { root.open() }
    function close(): void { root.close() }
    function toggle(): void { root.toggle() }
    function random(): void { root.randomAll() }
  }

  KeyboardPanel {
    id: panel
    anchorItem: root.anchorItem
    owner: root.barIdentity
    bar: root.bar
    open: root.opened
    centerOnBar: false
    padding: 0
    focusTarget: panel.loadedContent
    contentWidth: panel.fittedContentWidth(640)
    contentHeight: panel.fittedContentHeight(panel.loadedContentHeight)

    content: PanelKeyCatcher {
      id: keyCatcher
      property alias searchField: search
      property alias gridView: grid
      anchors.fill: parent
      implicitHeight: body.implicitHeight
      blocked: search.activeFocus
      onMoveRequested: function(dx, dy) { root.move(dx, dy) }
      onActivateRequested: root.activate()
      onReturnRequested: root.activate()
      onCloseRequested: root.back()
      onTabRequested: function(d) { root.cycleTab(d) }
      onTextKey: function(t) {
        if (t === "/") search.forceActiveFocus()
        else if (t === "r") root.randomHere()
        else if (t === "s") root.randomAll()
        else if (t === "\b" || t === "\x7f") root.back()
      }

      Rectangle {
        id: body
        anchors.fill: parent
        implicitHeight: column.implicitHeight + 36
        color: root.cBg

        Column {
          id: column
          x: 18; y: 16; width: parent.width - 36; spacing: 14

          // header
          Item {
            width: parent.width; height: 26
            Text { anchors.verticalCenter: parent.verticalCenter; text: "ATELIER"; color: root.cFg; font.family: root.pixel; font.weight: Font.Bold; font.pixelSize: 15 }
            Row {
              anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 18
              Repeater {
                model: root.monitors
                delegate: Item {
                  required property string modelData
                  width: monText.implicitWidth; height: 22
                  Text { id: monText; text: modelData; textFormat: Text.PlainText; color: root.monitor === modelData ? root.cFg : root.cMuted; font.family: root.mono; font.pixelSize: 12 }
                  Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: root.cCyan; visible: root.monitor === modelData }
                  MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: root.monitor = modelData }
                }
              }
              Text {
                text: "⤮ aleatório"; color: shuffleMouse.containsMouse ? root.cFg : root.cPink; font.family: root.mono; font.pixelSize: 12
                MouseArea { id: shuffleMouse; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.randomHere() }
              }
            }
          }
          Rectangle { width: parent.width; height: 1; color: root.cLine }

          // em uso
          Row {
            spacing: 16
            Rectangle {
              width: 176; height: 99; color: root.cPanel; border.width: 1; border.color: root.cFg; clip: true
              Image { anchors.fill: parent; anchors.margins: 1; source: root.currentItem ? root.fileUrl(root.currentItem.thumb) : ""; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 352 }
            }
            Column {
              anchors.verticalCenter: parent.verticalCenter; spacing: 6; width: column.width - 192
              Text { text: "EM USO · " + root.monitor; textFormat: Text.PlainText; color: root.cPink; font.family: root.pixel; font.pixelSize: 9 }
              Text { width: parent.width; text: root.currentItem ? root.currentItem.name : "fora da biblioteca do atelier"; textFormat: Text.PlainText; elide: Text.ElideRight; color: root.cFg; font.family: root.sans; font.pixelSize: 16; font.weight: Font.Medium }
              Label { color: root.cMuted; font.family: root.mono; width: parent.width; elide: Text.ElideRight; textFormat: Text.PlainText; text: root.currentItem ? root.useLine(root.currentItem) : "" }
            }
          }

          // tabs
          Row {
            spacing: 18
            Repeater {
              model: Model.TABS
              delegate: Item {
                required property string modelData
                width: tabText.implicitWidth; height: 22
                Text { id: tabText; text: modelData; textFormat: Text.PlainText; color: root.tab === modelData ? root.cFg : root.cMuted; font.family: root.mono; font.pixelSize: 12 }
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: root.cCyan; visible: root.tab === modelData }
                MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: root.setTab(modelData) }
              }
            }
          }

          // search
          TextField {
            id: search
            width: parent.width; height: 30
            placeholderText: "buscar (/)"; placeholderTextColor: root.cMuted
            color: root.cFg; font.family: root.mono; font.pixelSize: 12; leftPadding: 0
            background: Rectangle { color: "transparent"; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: search.activeFocus ? root.cCyan : root.cBorder } }
            onTextChanged: { root.query = text.trim(); root.cursor = 0 }
            Keys.onEscapePressed: root.back()
            Keys.onTabPressed: root.cycleTab(1)
            Keys.onBacktabPressed: root.cycleTab(-1)
            Keys.onReturnPressed: { keyCatcher.forceActiveFocus(); root.activate() }
            Keys.onDownPressed: keyCatcher.forceActiveFocus()
          }

          // section label
          Item {
            width: parent.width; height: 16
            Label { color: root.cMuted; font.family: root.mono;
              text: root.query !== "" ? "resultados " + root.shown.length : root.tab + " " + root.shown.length
            }
            Label { font.family: root.mono; anchors.right: parent.right; visible: indexProc.running; text: "atualizando…"; color: root.cDim }
          }

          // grid
          GridView {
            id: grid
            WheelScroll { flick: grid; step: grid.cellHeight * 2.5 }
            width: parent.width + 8; x: -4
            height: Math.min(3, Math.max(1, Math.ceil(count / 3))) * cellHeight
            cellWidth: Math.floor(width / 3)
            cellHeight: Math.round((cellWidth - 8) * 9 / 16) + 8
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: root.shown
            currentIndex: root.cursor
            ScrollBar.vertical: ScrollBar {
              width: 5; policy: ScrollBar.AsNeeded
              background: Item {}
              contentItem: Rectangle { implicitWidth: 3; color: root.cBorder }
            }
            delegate: Item {
              id: card
              required property var modelData
              required property int index
              readonly property bool selected: index === root.cursor
              width: grid.cellWidth; height: grid.cellHeight
              Rectangle {
                anchors.fill: frame; anchors.margins: -3; color: "transparent"; border.width: 2
                border.color: card.selected ? root.cCyan : root.cPink
                visible: card.selected || cardMouse.containsMouse
              }
              Rectangle {
                id: frame
                anchors.fill: parent; anchors.margins: 4
                color: root.cPanel; border.width: 1; border.color: root.cTile; clip: true
                Image {
                  anchors.fill: parent; anchors.margins: 1
                  source: root.fileUrl(card.modelData.thumb)
                  fillMode: Image.PreserveAspectCrop; asynchronous: true
                  sourceSize.width: 400
                }
                Rectangle {
                  visible: badge.text !== ""
                  x: 5; y: 5; width: badge.implicitWidth + 8; height: badge.implicitHeight + 2; color: root.cScrim
                  Text { id: badge; anchors.centerIn: parent; text: root.badgeText(card.modelData); textFormat: Text.PlainText; color: root.cFg; font.family: root.mono; font.pixelSize: 10 }
                }
                Text {
                  visible: card.modelData.favorite === true
                  anchors.top: parent.top; anchors.right: parent.right; anchors.margins: 5
                  text: "★"; textFormat: Text.PlainText; color: root.cPink; font.family: root.mono; font.pixelSize: 14
                }
                Rectangle {
                  visible: card.selected || cardMouse.containsMouse || (root.index.current || {})[root.monitor] === card.modelData.id
                  anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 6
                  height: cardLabel.implicitHeight + 8; color: root.cBg; border.width: 1; border.color: root.cFg
                  Text {
                    id: cardLabel
                    anchors.fill: parent; anchors.leftMargin: 7; anchors.rightMargin: 7; verticalAlignment: Text.AlignVCenter
                    text: ((root.index.current || {})[root.monitor] === card.modelData.id ? "● " : "") + card.modelData.name
                    textFormat: Text.PlainText; elide: Text.ElideRight
                    color: root.cFg; font.family: root.sans; font.pixelSize: 12; font.weight: Font.Medium
                  }
                }
              }
              MouseArea {
                id: cardMouse
                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: { root.cursor = card.index; root.activate() }
              }
            }
          }

          Label { font.family: root.mono;
            visible: root.status !== "" || root.index.items.length === 0
            width: parent.width; wrapMode: Text.Wrap
            text: root.status !== "" ? root.status : "lendo a biblioteca do atelier…"
            color: root.status.indexOf("erro") === 0 ? root.cPink : root.cMuted
          }
          Rectangle { width: parent.width; height: 1; color: root.cLine }
          Label { font.family: root.mono; text: "↵ aplicar   r aleatório   tab filtro   / buscar   esc fechar"; color: root.cDim }
        }
      }
    }
  }
}
