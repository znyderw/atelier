import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
import ".."
import "pending.js" as Pending

// Atelier interface (design: Atelier_front). Same session API as the classic ui/Main.qml.
ApplicationWindow {
    id: win
    width: 1440; height: 900
    minimumWidth: 1060; minimumHeight: 640
    visible: true
    title: 'Atelier'
    color: Style.bg

    readonly property bool live: typeof atelierLive !== 'undefined' && atelierLive
    readonly property var session: live ? liveLoader.item : demo
    property int page: 0
    property string toastText: ''
    // Workshop ids waiting on Steam (see pending.js); `expired` holds the ones past the window.
    property var pending: ({})
    property var expired: ({})
    readonly property bool hasPending: Object.keys(pending).length > 0

    Binding { target: Style; property: 'theme'; value: typeof atelierTheme !== 'undefined' && atelierTheme ? atelierTheme.palette : ({}) }
    Loader { id: liveLoader; active: win.live; sourceComponent: Component { LiveSession {} } }
    DemoSession { id: demo }
    Connections {
        target: win.live ? atelierBackend : null
        ignoreUnknownSignals: true
        function onMessage(message) { if (message !== 'Operação concluída.') win.tell(message) }
    }

    Timer {
        interval: Pending.TICK_MS; repeat: true; running: win.hasPending
        onTriggered: { win.session.rescan(function() { win.settlePending() }); win.settlePending() }
    }
    Connections {
        target: Qt.application
        function onStateChanged() { if (Qt.application.state === Qt.ApplicationActive && win.hasPending) win.session.rescan(function() { win.settlePending() }) }
    }
    Connections { target: win.session; ignoreUnknownSignals: true; function onWallpapersChanged() { win.settlePending() } }

    readonly property var monitorNames: (session && session.monitors) || []
    readonly property string currentId: session ? (session.applied[String(session.monitorIndex)] || '') : ''
    readonly property var currentWallpaper: wallpaperById(currentId)
    readonly property var activeTheme: (session && session.themes.find(t => t.id === session.activeTheme)) || null
    // Applied wallpaper palettes get internal names (atelier-<hash>); show them plainly.
    readonly property string activeThemeLabel: !session || !session.activeTheme ? '' : activeTheme ? activeTheme.name : /^atelier-[0-9a-f]+$/.test(session.activeTheme) ? 'paleta gerada' : session.activeTheme

    function asset(name) { return !name ? '' : /^(file:|https?:|qrc:|image:)/.test(name) ? name : Qt.resolvedUrl('../assets/' + name) }
    function wallpaperById(id) { return (id && session && session.wallpapers.find(w => w.id === id)) || null }
    function tell(message) { toastText = message; toast.restart() }
    function navigate(index) { page = index }
    function addPending(wid, kind) {
        pending = Pending.add(pending, wid, kind, Date.now())
        var e = Object.assign({}, expired); delete e[wid]; expired = e
    }
    function recheck(wid) { addPending(wid, 'install'); if (session) session.rescan(function() { win.settlePending() }) }
    function settlePending() {
        var set = {}
        for (var w of (session ? session.wallpapers : [])) { var m = /^workshop:(\d+)$/.exec(w.id); if (m) set[m[1]] = true }
        var r = Pending.settle(pending, set, Date.now(), Pending.WINDOW_MS)
        var e = Object.assign({}, expired), changed = false
        for (var wid of r.expired) {
            if (pending[wid].kind === 'install') { e[wid] = true; changed = true }
            else tell('a steam ainda não apagou o item. confira na steam.')
        }
        pending = r.pending
        if (changed) expired = e
    }
    function selectAll() { libraryPage.selectFirst(); explorePage.selectFirst() }
    function editTheme(id) { page = 2; themesPage.select(id) }
    function canApply() { return !live || (session.desktopEnabled && !session.busy && session.monitors.length > 0 && session.monitorIndex >= 0) }

    Rectangle { anchors.fill: parent; color: Style.bg }

    // ---------- header ----------
    Item {
        id: header
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.leftMargin: 36; anchors.rightMargin: 36
        height: 76
        Row {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 34
            Text { text: 'ATELIER'; color: Style.fg; font.family: Style.pixel; font.weight: Font.Bold; font.pixelSize: 20; anchors.verticalCenter: parent.verticalCenter }
            Row {
                spacing: 26
                anchors.verticalCenter: parent.verticalCenter
                FTab { number: '01'; text: 'biblioteca'; size: 13; active: win.page === 0; onClicked: win.navigate(0) }
                FTab { number: '02'; numberColor: Style.cyan; text: 'explorar'; size: 13; active: win.page === 1; accent: Style.cyan; onClicked: win.navigate(1) }
                FTab { number: '03'; text: 'temas'; size: 13; active: win.page === 2; accent: Style.pink; onClicked: win.navigate(2) }
            }
        }
        Row {
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
            spacing: 22
            Text {
                visible: win.live && win.session.busy
                anchors.verticalCenter: parent.verticalCenter
                text: 'trabalhando…'; color: Style.pink; font.family: Style.mono; font.pixelSize: 12
            }
            Text { id: clock; anchors.verticalCenter: parent.verticalCenter; color: Style.muted; font.family: Style.mono; font.pixelSize: 13; text: Qt.formatTime(new Date(), 'hh:mm') }
            Rectangle {
                width: 36; height: 36; color: gear.containsMouse ? Style.hover : 'transparent'; border.width: 1; border.color: Style.border
                Text { anchors.centerIn: parent; text: '✲'; color: Style.soft; font.pixelSize: 17 }
                MouseArea { id: gear; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: settings.open() }
                Accessible.name: 'Configurações'
            }
        }
        Timer { interval: 15000; running: true; repeat: true; onTriggered: clock.text = Qt.formatTime(new Date(), 'hh:mm') }
    }

    // ---------- pages ----------
    StackLayout {
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: header.bottom; anchors.bottom: parent.bottom
        anchors.leftMargin: 36; anchors.rightMargin: 36; anchors.bottomMargin: 16
        currentIndex: win.page
        LibraryPage { id: libraryPage; session: win.session; app: win; pending: win.pending }
        ExplorePage { id: explorePage; session: win.session; app: win; pending: win.pending; expired: win.expired; active: win.page === 1 }
        ThemesPage { id: themesPage; session: win.session; app: win }
    }

    // ---------- settings ----------
    Popup {
        id: settings
        modal: true; focus: true
        anchors.centerIn: Overlay.overlay
        width: 520; padding: 0
        background: Item {}
        Overlay.modal: Rectangle { color: Style.scrim }
        property bool showDiagnostics: false
        contentItem: PixelPanel {
            title: 'configurações'
            closable: true
            onClosed: settings.close()
            implicitHeight: 30 + settingsColumn.implicitHeight + 32
            Column {
                id: settingsColumn
                x: 18; y: 18; width: parent.width - 36; spacing: 20
                Column {
                    width: parent.width; spacing: 6
                    Text { text: 'cores ao trocar de wallpaper (padrão)'; color: Style.muted; font.family: Style.mono; font.pixelSize: 11 }
                    Repeater {
                        model: ['Cores do wallpaper', 'Manter cores atuais', 'Minha paleta default']
                        delegate: Row {
                            required property string modelData
                            spacing: 10; height: 30
                            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 11; height: 11; border.width: 1; border.color: Style.fg; color: win.session.globalPolicy === modelData ? Style.accent : 'transparent' }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: modelData.toLowerCase(); color: win.session.globalPolicy === modelData ? Style.fg : Style.option; font.family: Style.sans; font.pixelSize: 13
                                MouseArea { anchors.fill: parent; anchors.margins: -6; cursorShape: Qt.PointingHandCursor; enabled: win.canApply(); onClicked: win.session.setGlobal(modelData) }
                            }
                        }
                    }
                }
                Column {
                    width: parent.width; spacing: 8
                    Text { text: 'biblioteca'; color: Style.muted; font.family: Style.mono; font.pixelSize: 11 }
                    Text { text: win.session.wallpapers.length + ' wallpapers · ' + win.session.themes.length + ' temas · monitores: ' + (win.monitorNames.join(', ') || 'nenhum'); color: Style.fg; font.family: Style.sans; font.pixelSize: 13; wrapMode: Text.Wrap; width: parent.width }
                    Row {
                        spacing: 22
                        TextLink { text: 'importar imagem'; onClicked: importDialog.open() }
                        TextLink { text: 'atualizar biblioteca'; visible: win.live; enabled: !win.session.busy; onClicked: win.session.refresh() }
                    }
                }
                Column {
                    width: parent.width; spacing: 8
                    Row {
                        width: parent.width
                        Text { text: 'diagnóstico'; color: Style.muted; font.family: Style.mono; font.pixelSize: 11; width: parent.width - toggleDiag.width }
                        TextLink { id: toggleDiag; text: settings.showDiagnostics ? 'ocultar' : 'mostrar'; onClicked: settings.showDiagnostics = !settings.showDiagnostics }
                    }
                    Text {
                        width: parent.width
                        text: !win.live ? 'demonstração: nada no sistema é alterado.' : win.session.desktopEnabled ? 'conectado ao desktop.' : 'modo leitura: abra pelo atalho do Atelier para aplicar.'
                        color: Style.soft; font.family: Style.sans; font.pixelSize: 13; wrapMode: Text.Wrap
                    }
                    ScrollView {
                        visible: settings.showDiagnostics
                        width: parent.width; height: 200; clip: true
                        TextArea { readOnly: true; text: win.live ? win.session.diagnosticText : ''; color: Style.soft; font.family: Style.mono; font.pixelSize: 11; wrapMode: Text.Wrap; background: Rectangle { color: Style.bg; border.color: Style.line } }
                    }
                }
            }
        }
    }

    FileDialog { id: importDialog; title: 'Importar imagem'; nameFilters: ['Imagens (*.png *.jpg *.jpeg *.webp)']; onAccepted: win.session.importImage(selectedFile) }

    // ---------- toast ----------
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: 88
        width: Math.min(win.width - 120, toastLabel.implicitWidth + 32); height: toastLabel.implicitHeight + 20
        color: Style.panel; border.width: 1; border.color: Style.pink
        visible: toast.running && win.toastText !== ''
        z: 50
        Text { id: toastLabel; anchors.centerIn: parent; width: Math.min(win.width - 150, implicitWidth); text: win.toastText; textFormat: Text.PlainText; color: Style.fg; font.family: Style.mono; font.pixelSize: 12; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
    }
    Timer { id: toast; interval: 4500 }

    Shortcut { sequence: 'Ctrl+1'; onActivated: win.navigate(0) }
    Shortcut { sequence: 'Ctrl+2'; onActivated: win.navigate(1) }
    Shortcut { sequence: 'Ctrl+3'; onActivated: win.navigate(2) }

    // Opt-in capture for local validation: --capture <png> [--page n] [--select].
    Timer {
        interval: 2500
        running: Qt.application.arguments.indexOf('--capture') !== -1
        onTriggered: {
            let args = Qt.application.arguments, n = args.indexOf('--page')
            if (n >= 0) win.navigate(Number(args[n + 1]))
            if (args.indexOf('--select') !== -1) { libraryPage.selectFirst(); explorePage.selectFirst() }
            captureDelay.start()
        }
    }
    Timer {
        id: captureDelay
        interval: Qt.application.arguments.indexOf('--page') !== -1 && Qt.application.arguments[Qt.application.arguments.indexOf('--page') + 1] === '1' ? 6000 : 1800
        onTriggered: win.contentItem.grabToImage(function(result) { result.saveToFile(Qt.application.arguments[Qt.application.arguments.indexOf('--capture') + 1]); Qt.quit() })
    }
}
