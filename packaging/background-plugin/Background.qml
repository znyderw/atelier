import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import QtQuick.Effects
import QtQuick.Shapes
import qs.Commons
import qs.Ui
import "scenes.js" as Scenes
import "selector.js" as Sel

Item {
  id: root

  readonly property string home: Quickshell.env("HOME")
  readonly property string stateHome: home + "/.local/state"
  readonly property string currentBackgroundLink: stateHome + "/omarchy/current/background"

  property string currentBackground: ""
  property string displayedBackground: ""
  property string incomingBackground: ""
  property string oldBackground: ""
  property bool finishingTransition: false
  property int backgroundVersion: 0
  property int revealStartedVersion: -1
  property int pendingThemeVersion: -1
  property string pendingColorsRaw: ""
  property string pendingShellRaw: ""
  property real revealProgress: 1

  // Per-monitor picks from the double-click selector, keyed by screen name.
  // They only apply while the shared background is still the one they were
  // picked over, so a theme switch or `omarchy theme bg next` resets every
  // monitor to the shared background.
  readonly property string monitorBackgroundsPath: stateHome + "/omarchy/background-monitors.json"
  property var monitorBackgrounds: ({})
  property string monitorBackgroundsBase: ""
  // Monitor the legacy apply path (applyPickerSelection/atelierApply) targets.
  property string pickerScreen: ""
  // Carousel selector: open on the screen named here; "" = closed (nothing loaded).
  property string selectorScreen: ""
  property var selectorTarget: null
  property var selectorItems: []
  property var selectorCurrent: ({})
  property int selectorStart: 0
  readonly property string atelierCli: "/home/znyder/Projects/omarchy-wallpaper-manager/atelier-cli"
  readonly property string atelierIndexPath: home + "/.cache/atelier/index.json"
  property var pendingApply: null
  property var engineProjects: ({})
  property string pendingPalette: ""
  property int atelierPaletteExit: 0
  // While true, live wallpapers are stopped (frees VRAM) and the static
  // background shows instead. Toggled by GameMode start/end hooks.
  property bool engineSuspended: false

  // One Python supervisor owns every renderer (scenes and videos). Protocol:
  // JSON lines, see scenes.js. `wanted` is the last project asked for per
  // monitor, replayed whenever the supervisor (re)starts.
  readonly property string sceneSupervisor: home + "/Projects/omarchy-wallpaper-manager/packaging/scene_supervisor.py"
  property var sceneState: ({})
  property var wanted: ({})
  property var errorNotified: ({})
  // Respawn backoff (Scenes.restartBackoff); no fixed-interval retry.
  property var supervisorBackoff: undefined
  property double supervisorStartedAt: 0

  function supervisorSend(line) {
    if (supervisor.running) supervisor.write(line)
  }

  function setWant(monitor, project) {
    project = String(project || "")
    var changed = String(wanted[monitor] || "") !== project
    var w = Object.assign({}, wanted)
    if (project) w[monitor] = project
    else delete w[monitor]
    wanted = w
    // Same project: keep the state; the supervisor re-sends "live" if it runs.
    if (changed) forgetMonitor(monitor)
    supervisorSend(Scenes.wantLine(monitor, project))
  }

  function forgetMonitor(monitor) {
    var st = Object.assign({}, sceneState)
    delete st[monitor]
    sceneState = st
    var en = Object.assign({}, errorNotified)
    delete en[monitor]
    errorNotified = en
  }

  function flushSupervisor() {
    // Suspend first, so a replayed want never starts a renderer during a game.
    if (engineSuspended) supervisor.write(Scenes.controlLine("suspend"))
    for (var m in wanted) supervisor.write(Scenes.wantLine(m, wanted[m]))
  }

  function onSupervisorLine(data) {
    var r = Scenes.parseLine(data)
    if (r.kind === "state") {
      var st = Object.assign({}, sceneState)
      st[r.monitor] = { state: r.state, still: r.still }
      sceneState = st
      if (r.state === "live" && errorNotified[r.monitor]) {
        var en = Object.assign({}, errorNotified)
        delete en[r.monitor]
        errorNotified = en
      }
    } else if (r.kind === "error") {
      var key = r.monitor || ""
      if (errorNotified[key]) return
      var en2 = Object.assign({}, errorNotified)
      en2[key] = true
      errorNotified = en2
      Quickshell.execDetached(["notify-send", "Wallpaper Engine",
        (r.monitor ? "O wallpaper não pôde ser reproduzido em " + Scenes.escapeMarkup(r.monitor) + ": " : "Erro no Wallpaper Engine: ") + Scenes.escapeMarkup(r.message)])
    }
  }

  onEngineSuspendedChanged: supervisorSend(Scenes.controlLine(engineSuspended ? "suspend" : "resume"))

  Process {
    id: supervisor
    command: ["/usr/bin/python3", root.sceneSupervisor]
    stdinEnabled: true
    running: true
    stdout: SplitParser { onRead: function(data) { root.onSupervisorLine(data) } }
    onRunningChanged: {
      if (running) {
        root.supervisorStartedAt = Date.now()
        root.flushSupervisor()
      } else root.supervisorExited()
    }
  }

  function supervisorExited() {
    // Its renderers died with it: show the static images again. A global
    // error (no monitor) stays notified until a run lasts, so a broken
    // configuration notifies once instead of on every respawn.
    var b = Scenes.restartBackoff(supervisorBackoff, Date.now() - supervisorStartedAt)
    supervisorBackoff = b
    sceneState = ({})
    errorNotified = b.fastExits > 0 && errorNotified[""] ? { "": true } : ({})
    if (b.notify && !errorNotified[""])
      Quickshell.execDetached(["notify-send", "Wallpaper Engine", Scenes.escapeMarkup(
        "O supervisor das cenas parou várias vezes seguidas. Tentando de novo com intervalos maiores.")])
    supervisorRestart.interval = b.delay
    supervisorRestart.restart()
  }

  Timer {
    id: supervisorRestart
    interval: 2000
    onTriggered: supervisor.running = true
  }

  Timer {
    id: paletteQueue
    interval: 250
    repeat: true
    running: root.pendingPalette !== ""
    onTriggered: {
      if (paletteProc.running) return
      paletteProc.command = ["/usr/bin/python3", root.engineHelper, "palette", root.pendingPalette]
      root.pendingPalette = ""
      paletteProc.running = true
    }
  }

  Process {
    id: paletteProc
    onExited: function(exitCode, exitStatus) {
      root.atelierPaletteExit = exitCode
      if (exitCode !== 0)
        Quickshell.execDetached(["notify-send", "Cores do wallpaper", "Não foi possível aplicar a paleta. Consulte ~/.local/state/omarchy/wallpaper-engine/palette.log"])
    }
  }
  readonly property string engineHelper: "/home/znyder/Projects/omarchy-wallpaper-manager/packaging/engine_bridge.py"

  function saveMonitorBackgrounds() {
    monitorBackgroundsFile.setText(JSON.stringify({ base: currentBackground, monitors: monitorBackgrounds, engine: engineProjects }, null, 2) + "\n")
  }

  function applyPickerSelection(content) {
    if (!String(content || "").trim()) return
    try {
      var choice = JSON.parse(content)
      var projects = monitorBackgroundsBase === currentBackground ? Object.assign({}, engineProjects) : {}
      if (choice.project) projects[pickerScreen] = choice.project
      else delete projects[pickerScreen]
      engineProjects = projects
      setMonitorBackground(pickerScreen, choice.path)
      pendingPalette = choice.path
    } catch (e) { console.warn("Wallpaper Engine picker:", e) }
  }

  function imageUrl(path) {
    return Util.fileUrl(path)
  }

  function monitorBackground(screenName) {
    if (!currentBackground || monitorBackgroundsBase !== currentBackground) return ""
    return monitorBackgrounds[screenName] || ""
  }

  function setMonitorBackground(screenName, path) {
    path = String(path || "").trim()
    if (!screenName || !path || !currentBackground) return
    var next = monitorBackgroundsBase === currentBackground ? Object.assign({}, monitorBackgrounds) : {}
    next[screenName] = path
    monitorBackgroundsBase = currentBackground
    monitorBackgrounds = next
    saveMonitorBackgrounds()
  }

  function parseMonitorBackgrounds(content) {
    try {
      var parsed = JSON.parse(String(content || ""))
      engineProjects = parsed.engine && typeof parsed.engine === "object" ? parsed.engine : {}
      monitorBackgroundsBase = String(parsed.base || "")
      monitorBackgrounds = parsed.monitors && typeof parsed.monitors === "object" ? parsed.monitors : {}
    } catch (e) {
      engineProjects = {}
      monitorBackgroundsBase = ""
      monitorBackgrounds = {}
    }
    clearStaleMonitorBackgrounds()
  }

  // Forget picks once the shared background moves on, so returning to the
  // same shared background later doesn't bring old picks back.
  function clearStaleMonitorBackgrounds() {
    if (!currentBackground || !monitorBackgroundsBase || monitorBackgroundsBase === currentBackground) return
    engineProjects = {}
    monitorBackgroundsBase = ""
    monitorBackgrounds = {}
    monitorBackgroundsFile.setText("{}\n")
    // Also covers monitors without a panel (disconnected): drop their wants.
    for (var m in wanted) supervisorSend(Scenes.wantLine(m, ""))
    wanted = ({})
  }

  onCurrentBackgroundChanged: clearStaleMonitorBackgrounds()

  function refreshBackground() {
    if (!readlinkProc.running) readlinkProc.running = true
  }

  function setBackground(path, instant) {
    transitionBackground("", path, path, instant, false)
  }

  function transitionBackground(fromPath, path, finalPath, instant, force) {
    path = String(path || "").trim()
    finalPath = String(finalPath || path).trim()
    fromPath = String(fromPath || "").trim()
    if (!path || (!force && finalPath === currentBackground)) return
    currentBackground = finalPath
    backgroundVersion += 1
    revealStartedVersion = -1

    revealAnimation.stop()
    finishingTransition = false

    if (instant || !displayedBackground) {
      oldBackground = ""
      incomingBackground = ""
      displayedBackground = path
      revealProgress = 1
      return
    }

    oldBackground = fromPath || displayedBackground
    incomingBackground = path
    revealProgress = 0
  }

  function setPendingTheme(colorsB64, shellB64) {
    pendingColorsRaw = Util.decodeBase64(colorsB64)
    pendingShellRaw = Util.decodeBase64(shellB64)
    pendingThemeVersion = backgroundVersion
    pendingThemeFallbackTimer.restart()
  }

  function applyPendingTheme() {
    // Background polling can advance backgroundVersion while a theme switch is
    // pending; the latest theme payload should still apply.
    if (pendingThemeVersion < 0) return
    pendingThemeFallbackTimer.stop()
    Color.loadColors(pendingColorsRaw)
    // Color.loadShell also refreshes Style so the type scale flips with the
    // background reveal instead of waiting for a separate reload path.
    Color.loadShell(pendingShellRaw)
    Style.scheduleRefresh()
    pendingThemeVersion = -1
    pendingColorsRaw = ""
    pendingShellRaw = ""
  }

  function transitionBackgroundWithTheme(fromPath, path, finalPath, colorsB64, shellB64) {
    transitionBackground(fromPath, path, finalPath, false, true)
    setPendingTheme(colorsB64, shellB64)
    if (!incomingBackground || revealProgress >= 1) applyPendingTheme()
  }

  function startReveal(panel) {
    if (!incomingBackground) return
    panel.maskReady = true
    if (revealStartedVersion === backgroundVersion) return
    revealStartedVersion = backgroundVersion
    applyPendingTheme()
    revealAnimation.restart()
  }

  function screenByName(screenName) {
    for (var i = 0; i < Quickshell.screens.length; ++i)
      if (Quickshell.screens[i].name === screenName) return Quickshell.screens[i]
    return null
  }

  function openSelector(screenName) {
    var target = screenByName(screenName)
    if (!target) {
      console.warn("atelier selector: unknown monitor", screenName)
      return
    }
    atelierIndexFile.reload()
    var parsed = Sel.parseIndex(atelierIndexFile.text())
    if (!parsed) {
      Quickshell.execDetached(["notify-send", "atelier", "lista de wallpapers indisponível. rode atelier-cli reindex."])
      Quickshell.execDetached([atelierCli, "reindex"])
      return
    }
    // Reset first so an open selector is torn down and the Loader recreates it.
    selectorScreen = ""
    selectorItems = parsed.items
    selectorCurrent = parsed.current
    selectorStart = Sel.startIndex(parsed.items, parsed.current, screenName)
    selectorTarget = target
    selectorScreen = screenName
  }

  function closeSelector() {
    selectorScreen = ""
    selectorItems = []
  }

  function selectorChosen(item) {
    var monitor = selectorScreen
    var current = selectorCurrent
    closeSelector()
    if (!item || !monitor || !Sel.shouldApply(item, current, monitor)) return
    pendingApply = Sel.applyCommand(atelierCli, item.id, monitor)
    startPendingApply()
  }

  function startPendingApply() {
    if (!pendingApply || applyProc.running) return
    applyProc.stderrText = ""
    applyProc.lastExit = -1
    applyProc.stderrDone = false
    applyProc.command = pendingApply
    pendingApply = null
    applyProc.running = true
    applyStartCheck.restart()
  }

  // Quickshell's Process emits nothing when the program cannot start at all.
  Timer {
    id: applyStartCheck
    interval: 1500
    repeat: false
    onTriggered: {
      if (applyProc.running || applyProc.lastExit >= 0) return
      Quickshell.execDetached(["notify-send", "atelier", "não foi possível iniciar o atelier-cli."])
      root.startPendingApply()
    }
  }

  // Notify once both the exit code and the full stderr are in, whatever order they arrive.
  function finishApply() {
    if (applyProc.lastExit < 0 || !applyProc.stderrDone) return
    if (applyProc.lastExit !== 0) {
      var line = String(applyProc.stderrText || "").split("\n").map(function(l) { return l.trim() }).filter(function(l) { return l !== "" })[0] || ""
      if (!line) line = "não foi possível aplicar o wallpaper."
      Quickshell.execDetached(["notify-send", "atelier", Scenes.escapeMarkup(line.substring(0, 200))])
    }
    applyProc.lastExit = -1
    applyProc.stderrDone = false
    startPendingApply()
  }

  function openSelectorForFocused() {
    var monitor = Hyprland.focusedMonitor
    if (monitor && monitor.name) openSelector(monitor.name)
  }

  function openThemeSwitcher() {
    if (!themeSwitchProc.running) themeSwitchProc.running = true
  }

  FileView {
    id: atelierIndexFile
    path: root.atelierIndexPath
    blockAllReads: true
    printErrors: false
  }

  Process {
    id: applyProc
    property string stderrText: ""
    property bool stderrDone: false
    property int lastExit: -1
    stderr: StdioCollector {
      onStreamFinished: {
        applyProc.stderrText = text
        applyProc.stderrDone = true
        root.finishApply()
      }
    }
    onExited: function(exitCode, exitStatus) {
      applyProc.lastExit = exitCode
      root.finishApply()
    }
  }

  // Close the selector if its monitor goes away.
  Connections {
    target: Quickshell
    function onScreensChanged() {
      if (root.selectorScreen !== "" && !root.screenByName(root.selectorScreen)) root.closeSelector()
    }
  }

  Loader {
    id: selectorLoader
    active: root.selectorScreen !== ""
    sourceComponent: PanelWindow {
      screen: root.selectorTarget
      anchors { top: true; bottom: true; left: true; right: true }
      color: "transparent"
      exclusionMode: ExclusionMode.Ignore
      WlrLayershell.layer: WlrLayer.Overlay
      WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
      WlrLayershell.namespace: "atelier-selector"

      Selector {
        anchors.fill: parent
        focus: true
        items: root.selectorItems
        currentIndex: root.selectorStart
        onChosen: function(item) { root.selectorChosen(item) }
        onDismissed: root.closeSelector()
      }
    }
  }

  FileView {
    id: monitorBackgroundsFile
    path: root.monitorBackgroundsPath
    printErrors: false
    onLoaded: root.parseMonitorBackgrounds(text())
  }

  Process {
    id: themeSwitchProc
    command: ["bash", "-c", "theme=$(omarchy-theme-switcher); [[ -n $theme ]] && omarchy-theme-set \"$theme\" >/dev/null 2>&1 &"]
    onExited: root.refreshBackground()
  }

  Process {
    id: readlinkProc
    command: ["readlink", "-f", root.currentBackgroundLink]
    stdout: StdioCollector {
      onStreamFinished: root.setBackground(String(text || "").trim(), false)
    }
  }

  IpcHandler {
    target: "background"

    // `omarchy-shell background pickFocused` opens the carousel selector on the
    // focused monitor; `pick <monitor>` on a named one.

    // Atelier bridge v1. The existing background plugin remains the sole player owner.
    function atelierCapabilities(): string {
      return JSON.stringify({ version: 1, apply: true, busy: paletteProc.running || root.pendingPalette !== "", paletteExit: root.atelierPaletteExit, engine: "supervisor" })
    }

    function atelierApply(screenName: string, payload: string): string {
      try {
        var choice = JSON.parse(payload)
        if (choice.version !== 1 || typeof choice.path !== "string" || choice.path.charAt(0) !== "/" ||
            typeof choice.project !== "string" || (choice.project && choice.project.charAt(0) !== "/"))
          return JSON.stringify({ok:false,error:"Escolha inválida"})
        var found = false
        for (var i=0; i<Quickshell.screens.length; ++i)
          if (Quickshell.screens[i].name === screenName) found = true
        if (!found) return JSON.stringify({ok:false,error:"Monitor desconectado"})
        if (paletteProc.running || root.pendingPalette)
          return JSON.stringify({ok:false,error:"Background ocupado; aguarde a operação atual"})
        root.atelierPaletteExit = 0
        root.pickerScreen = screenName
        root.applyPickerSelection(JSON.stringify(choice))
        return JSON.stringify({ok:true,version:1,monitor:screenName})
      } catch (error) { return JSON.stringify({ok:false,error:String(error)}) }
    }

    function pickFocused(): void {
      root.openSelectorForFocused()
    }

    function pick(screenName: string): void {
      root.openSelector(screenName)
    }

    function refresh(): void {
      root.refreshBackground()
    }

    // `omarchy-shell background suspendEngine` / `resumeEngine`
    function suspendEngine(): void {
      root.engineSuspended = true
    }

    function resumeEngine(): void {
      root.engineSuspended = false
    }

    function engineStatus(): string {
      return root.engineSuspended ? "suspended" : "active"
    }

    function set(path: string): void {
      root.setBackground(path, false)
    }

    function setInstant(path: string): void {
      root.setBackground(path, true)
    }

    function transition(fromPath: string, path: string): void {
      root.transitionBackground(fromPath, path, path, false, false)
    }

    function themeTransition(fromPath: string, path: string, finalPath: string, colorsB64: string, shellB64: string): void {
      root.transitionBackgroundWithTheme(fromPath, path, finalPath, colorsB64, shellB64)
    }
  }

  Timer {
    id: pendingThemeFallbackTimer
    interval: 300
    repeat: false
    onTriggered: root.applyPendingTheme()
  }

  NumberAnimation {
    id: revealAnimation
    target: root
    property: "revealProgress"
    from: 0
    to: 1
    duration: 420
    easing.type: Easing.InOutCubic
    onFinished: {
      if (root.incomingBackground) {
        root.displayedBackground = root.currentBackground || root.incomingBackground
        root.finishingTransition = true
      }
      root.revealProgress = 1
    }
  }

  Component.onCompleted: refreshBackground()

  Variants {
    model: Quickshell.screens

    PanelWindow {
      id: panel
      required property var modelData

      screen: modelData
      visible: !remapGuard.remapping
      anchors { top: true; bottom: true; left: true; right: true }

      ScreenMoveRemap {
        id: remapGuard
        window: panel
      }
      color: "transparent"
      // Keep render updates enabled. The background layer has been observed to
      // lose its committed buffer while parked with updatesEnabled=false,
      // leaving a black desktop until omarchy-shell is restarted. The wallpaper
      // itself is static, so this favors correctness over a small render-loop
      // optimization.
      updatesEnabled: true

      property bool maskReady: false
      readonly property var sceneEntry: root.sceneState[modelData.name]
      readonly property bool live: !!sceneEntry && sceneEntry.state === "live"

      function maybeStartReveal() {
        if (!root.incomingBackground || root.revealProgress !== 0 || maskReady) return
        if (incomingFrame.status !== Image.Ready) return
        Qt.callLater(function() {
          if (!root.incomingBackground || root.revealProgress !== 0 || maskReady) return
          if (incomingFrame.status !== Image.Ready) return
          root.startReveal(panel)
        })
      }

      WlrLayershell.namespace: "omarchy-background"
      // Keep the transparent click target above the renderer's background surface.
      WlrLayershell.layer: panel.desiredProject ? WlrLayer.Bottom : WlrLayer.Background
      WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
      exclusionMode: ExclusionMode.Ignore

      // This monitor's own pick, drawn over the shared background. The
      // previous pick stays underneath until the new one has faded in.
      readonly property string ownBackground: root.monitorBackground(modelData.name)
      property string shownOwnBackground: ""
      property string previousOwnBackground: ""

      onOwnBackgroundChanged: {
        if (!ownBackground) return
        previousOwnBackground = ownFrame.opacity > 0 ? shownOwnBackground : ""
        shownOwnBackground = ownBackground
      }


      Item {
        anchors.fill: parent
        visible: !panel.live

      Image {
        id: base
        anchors.fill: parent
        source: root.imageUrl(root.displayedBackground)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: true
        onStatusChanged: {
          if (status === Image.Ready && root.finishingTransition) {
            root.incomingBackground = ""
            root.oldBackground = ""
            root.finishingTransition = false
          }
        }
      }

      Image {
        id: oldFrame
        anchors.fill: parent
        source: root.imageUrl(root.oldBackground)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: false
        smooth: true
        mipmap: true
        visible: root.oldBackground !== "" && root.revealProgress < 1
        onStatusChanged: panel.maybeStartReveal()
      }

      Item {
        id: incomingLayer
        anchors.fill: parent
        visible: root.incomingBackground !== "" && incomingFrame.status === Image.Ready && (root.revealProgress >= 1 || panel.maskReady)
        layer.enabled: root.incomingBackground !== "" && root.revealProgress < 1
        layer.smooth: true
        layer.effect: MultiEffect {
          maskEnabled: true
          maskSource: revealMask
          maskThresholdMin: 0.5
          maskSpreadAtMin: 0.02
        }

        Image {
          id: incomingFrame
          anchors.fill: parent
          source: root.imageUrl(root.incomingBackground)
          fillMode: Image.PreserveAspectCrop
          asynchronous: true
          cache: false
          smooth: true
          mipmap: true
          onStatusChanged: panel.maybeStartReveal()
        }
      }

      Item {
        id: revealMask
        anchors.fill: parent
        visible: false
        layer.enabled: true

        readonly property real slant: -0.18
        readonly property real centerTop: width / 2 - slant * height / 2
        readonly property real centerBottom: width / 2 + slant * height / 2
        readonly property real reach: width / 2 + Math.abs(slant) * height / 2 + 4
        readonly property real spread: reach * root.revealProgress

        Shape {
          anchors.fill: parent
          antialiasing: true
          preferredRendererType: Shape.CurveRenderer
          ShapePath {
            fillColor: "white"
            strokeColor: "transparent"
            startX: revealMask.centerTop - revealMask.spread; startY: 0
            PathLine { x: revealMask.centerTop + revealMask.spread; y: 0 }
            PathLine { x: revealMask.centerBottom + revealMask.spread; y: revealMask.height }
            PathLine { x: revealMask.centerBottom - revealMask.spread; y: revealMask.height }
            PathLine { x: revealMask.centerTop - revealMask.spread; y: 0 }
          }
        }
      }

      Image {
        anchors.fill: parent
        source: root.imageUrl(panel.previousOwnBackground)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        visible: panel.previousOwnBackground !== "" && panel.ownBackground !== ""
      }

      Image {
        id: ownFrame
        anchors.fill: parent
        source: root.imageUrl(panel.shownOwnBackground)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        smooth: true
        mipmap: true
        opacity: panel.ownBackground !== "" && status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.InOutCubic } }
        onOpacityChanged: if (opacity === 1) panel.previousOwnBackground = ""
      }

      // Photo of the scene, shown until its renderer is live and again
      // before the renderer stops. An empty path keeps the static image.
      Image {
        anchors.fill: parent
        source: panel.sceneEntry && panel.sceneEntry.still ? root.imageUrl(panel.sceneEntry.still) : ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: false
        visible: !!(panel.sceneEntry && panel.sceneEntry.still) && Scenes.stillVisible(panel.desiredProject, panel.sceneEntry)
      }

      } // Static images are hidden while this monitor has a live wallpaper.

      readonly property string desiredProject: root.monitorBackgroundsBase === root.currentBackground
        ? String(root.engineProjects[modelData.name] || "") : ""
      onDesiredProjectChanged: root.setWant(modelData.name, desiredProject)
      Component.onCompleted: root.setWant(modelData.name, desiredProject)

      Connections {
        target: root
        function onIncomingBackgroundChanged() {
          panel.maskReady = false
          panel.maybeStartReveal()
        }
      }

      MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton
        onDoubleClicked: function(mouse) {
          if (mouse.button === Qt.LeftButton) root.openSelector(panel.modelData.name)
          mouse.accepted = true
        }
      }
    }
  }
}
