import QtQuick
import QtQuick.Controls.Basic
import "themefilter.js" as Filter

// Temas tab of explorar: community theme list (omarchy.org) through atelierExplorer.
// Installing never applies; APLICAR is a separate, explicit action.
FocusScope {
    id: page
    property var session
    property var app
    property bool active: false
    property string query: ''
    property var items: []
    property bool loading: false
    property bool loaded: false
    property string error: ''
    property int requestId: 0
    property var selected: null
    property bool started: false
    property string installing: ''
    signal sourceRequested(string source)

    property var explorer: typeof atelierExplorer !== 'undefined' ? atelierExplorer : null
    readonly property var shown: Filter.filterThemes(items, query)
    readonly property var have: {
        var set = {}
        for (var t of (session ? session.themes : [])) set[t.id] = true
        return set
    }

    function isInstalled(item) { return !!item && (session && session.themes ? !!have[item.folder] : !!item.installed) }
    function repoUrl(item) { return item && item.repo ? (/^https?:\/\//.test(item.repo) ? item.repo : 'https://' + item.repo) : '' }
    function repoLabel(item) { return item && item.repo ? String(item.repo).replace(/^https?:\/\//, '') : '' }
    function load(refresh) {
        if (!explorer) return
        loading = true; error = ''
        explorer.loadThemes(++requestId, refresh)
    }
    function install() {
        if (!selected || !explorer || installing) return
        installing = selected.folder
        explorer.installTheme(selected.repo)
    }
    function apply() {
        if (!selected || !app.canApply()) return
        session.setTheme(selected.folder)
        if (!app.live) app.tell('demonstração: o tema só mudou aqui.')
    }
    onActiveChanged: if (active) { forceActiveFocus(); if (!started) { started = true; load(false) } }

    Connections {
        target: page.explorer
        ignoreUnknownSignals: true
        function onThemeResults(id, got, error) {
            if (id !== page.requestId) return
            page.loading = false; page.loaded = true
            if (error) { page.error = error; return }
            page.items = got
        }
        function onThemeInstalled(repo, folder, error) {
            page.installing = ''
            if (error) { page.app.tell(error); return }
            page.app.tell('tema instalado. aplique quando quiser.')
            page.session.rescan(function() {})
        }
    }

    Keys.onPressed: function(event) {
        if (event.key === Qt.Key_Escape && selected) { selected = null; event.accepted = true }
        else if (event.text === '/' && explorer) { searchField.forceActiveFocus(); event.accepted = true }
    }

    // ---------- filter row ----------
    Item {
        id: filters
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        height: 42
        Row {
            anchors.verticalCenter: parent.verticalCenter; spacing: 26
            FTab { text: 'wallhaven'; active: false; accent: Style.cyan; onClicked: page.sourceRequested('wallhaven') }
            FTab { text: 'workshop'; active: false; accent: Style.cyan; onClicked: page.sourceRequested('workshop') }
            FTab { text: 'temas'; active: true; accent: Style.cyan }
        }
        Row {
            visible: page.explorer !== null
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 26
            TextLink { anchors.verticalCenter: parent.verticalCenter; text: 'atualizar lista'; onClicked: page.load(true) }
            TextField {
                id: searchField
                width: 210; height: 30
                placeholderText: 'buscar tema'; placeholderTextColor: Style.muted
                color: Style.fg; font.family: Style.mono; font.pixelSize: 12; leftPadding: 0
                maximumLength: 100
                background: Rectangle { color: 'transparent'; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: searchField.activeFocus ? Style.cyan : Style.border } }
                onTextChanged: page.query = text
                Keys.onEscapePressed: { text = ''; page.forceActiveFocus() }
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Style.line }
    }

    // ---------- grid ----------
    Flickable {
        id: flick
        WheelScroll { flick: flick; step: 480 }
        visible: page.explorer !== null
        anchors.left: parent.left; anchors.top: filters.bottom; anchors.topMargin: 18; anchors.bottom: parent.bottom
        width: parent.width - (page.selected ? details.width + 30 : 0)
        contentWidth: width; contentHeight: grid.height + footer.height + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {
            width: 6; policy: ScrollBar.AsNeeded
            background: Item {}
            contentItem: Rectangle { implicitWidth: 4; color: Style.border }
        }
        CardGrid {
            id: grid
            x: 4; y: 4; width: flick.width - 12
            items: page.shown
            accent: Style.cyan
            remote: true
            selectedId: page.selected ? page.selected.id : ''
            badgeRightFor: function(item) { return page.isInstalled(item) ? '✓ instalado' : '' }
            onPicked: function(item) { page.selected = item; page.forceActiveFocus() }
            onContext: function(item) { Qt.openUrlExternally(page.repoUrl(item)) }
        }
        Text {
            id: footer
            anchors.top: grid.bottom; anchors.topMargin: 22; x: 4
            width: flick.width - 12; wrapMode: Text.Wrap; textFormat: Text.PlainText
            text: page.error ? page.error : page.loading ? 'carregando…' : page.shown.length === 0 && page.loaded ? 'nada encontrado.' :
                  page.shown.length ? page.shown.length + ' temas' : ''
            color: page.error ? Style.pink : Style.dim; font.family: Style.mono; font.pixelSize: 11
            MouseArea { anchors.fill: parent; enabled: page.error !== ''; cursorShape: Qt.PointingHandCursor; onClicked: page.load(false) }
        }
    }

    // ---------- demo ----------
    PixelPanel {
        visible: page.explorer === null
        anchors.top: filters.bottom; anchors.topMargin: 40; anchors.horizontalCenter: parent.horizontalCenter
        width: 520; height: 30 + noticeColumn.implicitHeight + 40
        title: 'temas'
        Column {
            id: noticeColumn
            x: 18; y: 18; width: parent.width - 36; spacing: 14
            Text {
                width: parent.width; wrapMode: Text.Wrap
                text: 'Demonstração: a lista de temas da comunidade não carrega aqui. Na versão real ela vem do omarchy.org.'
                color: Style.soft; font.family: Style.sans; font.pixelSize: 14; lineHeight: 1.3
            }
            TextLink { text: 'abrir o omarchy.org'; lineColor: Style.cyan; onClicked: Qt.openUrlExternally('https://omarchy.org/themes') }
        }
    }

    // ---------- details ----------
    PixelPanel {
        id: details
        visible: page.selected !== null && page.explorer !== null
        anchors.right: parent.right; anchors.top: filters.bottom; anchors.topMargin: 18; anchors.rightMargin: 6
        width: 330
        height: Math.min(30 + column.implicitHeight + 30, page.height - filters.height - 18)
        title: 'temas'
        closable: true
        onClosed: page.selected = null
        readonly property var item: page.selected || ({})
        readonly property bool installed: page.isInstalled(page.selected)
        readonly property bool busy: page.installing !== '' && page.installing === item.folder
        Flickable {
            id: detailScroll
            WheelScroll { flick: detailScroll; step: 280 }
            anchors.fill: parent; clip: true; boundsBehavior: Flickable.StopAtBounds
            contentHeight: column.implicitHeight + 30
            Column {
                id: column
                x: 14; y: 14; width: parent.width - 28; spacing: 18
                Rectangle {
                    width: parent.width; height: 170; color: Style.tileFill; border.width: 1; border.color: Style.tileBorder; clip: true
                    Image {
                        anchors.fill: parent; anchors.margins: 1; source: details.item.thumb || ''; fillMode: Image.PreserveAspectCrop
                        asynchronous: true; cache: false; sourceSize.width: 660; sourceSize.height: 340
                    }
                }
                Column {
                    width: parent.width; spacing: 6
                    Text { width: parent.width; text: details.item.name || ''; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: Style.fg; font.family: Style.sans; font.pixelSize: 19; font.weight: Font.DemiBold }
                    Text { width: parent.width; text: page.repoLabel(details.item); textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere; color: Style.muted; font.family: Style.mono; font.pixelSize: 11 }
                }
                PixelButton { visible: details.installed; width: parent.width; text: 'APLICAR'; fill: Style.cyan; enabled: page.app.canApply(); onClicked: page.apply() }
                PixelButton { visible: !details.installed; width: parent.width; text: 'INSTALAR'; fill: Style.cyan; enabled: page.installing === ''; onClicked: page.install() }
                Text {
                    visible: details.busy
                    width: parent.width; wrapMode: Text.Wrap; text: 'baixando o tema…'
                    color: Style.dim; font.family: Style.mono; font.pixelSize: 11
                }
                TextLink { text: 'abrir no github'; onClicked: Qt.openUrlExternally(page.repoUrl(details.item)) }
            }
        }
    }
}
