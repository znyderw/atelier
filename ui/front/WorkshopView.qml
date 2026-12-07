import QtQuick
import QtQuick.Controls.Basic

// Workshop tab of explorar: search through the Steam API (atelierExplorer), install and
// remove are done by Steam itself; the library is rescanned while an id is pending.
FocusScope {
    id: page
    property var session
    property var app
    property var pending: ({})
    property var expired: ({})
    property bool active: false
    property string sort: 'populares'
    property string kind: 'todos'
    property bool anime: false
    property string query: ''
    property var items: []
    property string cursor: ''
    property bool loading: false
    property bool loaded: false
    property bool resetting: true
    property string error: ''
    property bool noKey: false
    property int requestId: 0
    property var selected: null
    property bool started: false
    signal sourceRequested(string source)

    property var explorer: typeof atelierExplorer !== 'undefined' ? atelierExplorer : null
    readonly property var installed: {
        var set = {}
        for (var w of (session ? session.wallpapers : [])) {
            var m = /^workshop:(\d+)$/.exec(w.id)
            if (m) set[m[1]] = true
        }
        return set
    }
    readonly property string steamHome: 'steam://openurl/https://steamcommunity.com/app/431960/workshop/'

    function stateOf(item) {
        if (!item) return ''
        if (installed[item.wid]) return 'installed'
        if (pending[item.wid] && pending[item.wid].kind === 'install') return 'waiting'
        if (expired[item.wid]) return 'expired'
        return ''
    }
    function openSteam(wid) { if (/^\d+$/.test(String(wid))) Qt.openUrlExternally('steam://url/CommunityFilePage/' + wid) }
    function install() { if (!selected) return; openSteam(selected.wid); app.addPending(selected.wid, 'install') }
    function apply() {
        if (!selected || !app.canApply()) return
        session.applyWallpaper('workshop:' + selected.wid)
        if (!app.live) app.tell('demonstração: o wallpaper só mudou aqui.')
    }
    function setSort(value) { sort = value; reload() }
    function setKind(value) { kind = value; reload() }
    function reload() { selected = null; items = []; cursor = ''; loaded = false; noKey = false; fetch(true) }
    function fetch(reset) {
        if (!explorer) return
        if (!reset && (loading || !cursor)) return
        resetting = reset; loading = true; error = ''
        explorer.searchWorkshop(++requestId, sort, kind, query.trim().slice(0, 100), reset ? '' : cursor, anime)
    }
    onActiveChanged: if (active) { forceActiveFocus(); if (!started) { started = true; reload() } }

    Connections {
        target: page.explorer
        ignoreUnknownSignals: true
        function onWorkshopResults(id, got, next, total, code, message) {
            if (id !== page.requestId) return
            page.loading = false; page.loaded = true
            if (code === 'nokey') { page.noKey = true; page.items = []; page.cursor = ''; return }
            if (code) { page.error = message || 'não foi possível falar com o workshop.'; return }
            page.items = page.resetting ? got : page.items.concat(got)
            page.cursor = next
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
            FTab { text: 'workshop'; active: true; accent: Style.cyan }
            FTab { text: 'temas'; active: false; accent: Style.cyan; onClicked: page.sourceRequested('temas') }
            Text { visible: page.explorer !== null; text: '//'; color: Style.dim; font.family: Style.mono; font.pixelSize: 12 }
            FTab { visible: page.explorer !== null; text: 'populares'; active: page.sort === 'populares'; accent: 'transparent'; onClicked: page.setSort('populares') }
            FTab { visible: page.explorer !== null; text: 'recentes'; active: page.sort === 'recentes'; accent: 'transparent'; onClicked: page.setSort('recentes') }
            FTab { visible: page.explorer !== null; text: 'votados'; active: page.sort === 'votados'; accent: 'transparent'; onClicked: page.setSort('votados') }
            Text { visible: page.explorer !== null; text: '//'; color: Style.dim; font.family: Style.mono; font.pixelSize: 12 }
            FTab { visible: page.explorer !== null; text: 'todos'; active: page.kind === 'todos'; accent: 'transparent'; onClicked: page.setKind('todos') }
            FTab { visible: page.explorer !== null; text: 'cenas'; active: page.kind === 'cenas'; accent: 'transparent'; onClicked: page.setKind('cenas') }
            FTab { visible: page.explorer !== null; text: 'vídeos'; active: page.kind === 'videos'; accent: 'transparent'; onClicked: page.setKind('videos') }
            FTab { visible: page.explorer !== null; text: (page.anime ? '■ ' : '□ ') + 'anime'; active: page.anime; accent: 'transparent'; onClicked: { page.anime = !page.anime; page.reload() } }
        }
        TextField {
            id: searchField
            visible: page.explorer !== null
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
            width: 210; height: 30
            placeholderText: 'buscar no workshop'; placeholderTextColor: Style.muted
            color: Style.fg; font.family: Style.mono; font.pixelSize: 12; leftPadding: 0
            maximumLength: 100
            background: Rectangle { color: 'transparent'; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: searchField.activeFocus ? Style.cyan : Style.border } }
            onAccepted: { page.query = text; page.reload() }
            Keys.onEscapePressed: { if (text) { text = ''; page.query = ''; page.reload() } page.forceActiveFocus() }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Style.line }
    }

    // ---------- grid ----------
    Flickable {
        id: flick
        WheelScroll { flick: flick; step: 480 }
        visible: page.explorer !== null && !page.noKey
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
        onContentYChanged: if (contentY + height > contentHeight - 500) page.fetch(false)
        CardGrid {
            id: grid
            x: 4; y: 4; width: flick.width - 12
            items: page.items
            accent: Style.cyan
            remote: true
            selectedId: page.selected ? page.selected.id : ''
            badgeFor: function(item) { return '▶ ' + item.kind }
            badgeRightFor: function(item) {
                var s = page.stateOf(item)
                return s === 'installed' ? '✓ instalado' : s === 'waiting' ? 'aguardando a steam' : s === 'expired' ? 'a steam ainda não terminou' : ''
            }
            onPicked: function(item) { page.selected = item; page.forceActiveFocus() }
            onContext: function(item) { page.openSteam(item.wid) }
        }
        Text {
            id: footer
            anchors.top: grid.bottom; anchors.topMargin: 22; x: 4
            width: flick.width - 12; wrapMode: Text.Wrap; textFormat: Text.PlainText
            text: page.error ? page.error : page.loading ? 'carregando…' : page.items.length === 0 && page.loaded ? 'nada encontrado.' :
                  !page.cursor && page.items.length ? 'fim dos resultados.' : '24 por página, as próximas carregam ao chegar no fim'
            color: page.error ? Style.pink : Style.dim; font.family: Style.mono; font.pixelSize: 11
            MouseArea { anchors.fill: parent; enabled: page.error !== ''; cursorShape: Qt.PointingHandCursor; onClicked: page.items.length ? page.fetch(false) : page.reload() }
        }
    }

    // ---------- no key / demo ----------
    PixelPanel {
        visible: page.explorer === null || page.noKey
        anchors.top: filters.bottom; anchors.topMargin: 40; anchors.horizontalCenter: parent.horizontalCenter
        width: 520; height: 30 + noticeColumn.implicitHeight + 40
        title: 'workshop'
        Column {
            id: noticeColumn
            x: 18; y: 18; width: parent.width - 36; spacing: 14
            Text {
                width: parent.width; wrapMode: Text.Wrap
                text: page.explorer === null ? 'Demonstração: a busca no Workshop não roda aqui. Na versão real ela usa a sua chave da Steam.' : 'a busca no workshop usa a sua chave da steam em ~/.config/atelier/steam-api-key.'
                color: Style.soft; font.family: Style.sans; font.pixelSize: 14; lineHeight: 1.3
            }
            Row {
                spacing: 22
                TextLink { visible: page.explorer !== null; text: 'criar uma chave'; lineColor: Style.cyan; onClicked: Qt.openUrlExternally('https://steamcommunity.com/dev/apikey') }
                TextLink { text: 'abrir o workshop na steam'; lineColor: Style.cyan; onClicked: Qt.openUrlExternally(page.steamHome) }
            }
        }
    }

    // ---------- details ----------
    PixelPanel {
        id: details
        visible: page.selected !== null && page.explorer !== null && !page.noKey
        anchors.right: parent.right; anchors.top: filters.bottom; anchors.topMargin: 18; anchors.rightMargin: 6
        width: 330
        height: Math.min(30 + column.implicitHeight + 30, page.height - filters.height - 18)
        title: 'workshop'
        closable: true
        onClosed: page.selected = null
        readonly property var item: page.selected || ({})
        readonly property string state: page.stateOf(page.selected)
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
                    Text {
                        width: parent.width; wrapMode: Text.Wrap; textFormat: Text.PlainText
                        text: [details.item.kind, details.item.res, ((details.item.size || 0) / 1048576).toFixed(1) + ' MB', (details.item.subs || 0) + ' inscritos'].filter(Boolean).join(' / ')
                        color: Style.muted; font.family: Style.mono; font.pixelSize: 11
                    }
                    Text {
                        visible: !!details.item.tags && details.item.tags.length > 0
                        width: parent.width; wrapMode: Text.Wrap; textFormat: Text.PlainText
                        text: 'tags: ' + (details.item.tags || []).join(', ')
                        color: Style.muted; font.family: Style.mono; font.pixelSize: 11
                    }
                }
                Column {
                    visible: details.state === 'installed' && page.app.monitorNames.length > 1
                    width: parent.width; spacing: 8
                    Text { text: 'monitor'; color: Style.muted; font.family: Style.mono; font.pixelSize: 11 }
                    Row {
                        spacing: 20
                        Repeater {
                            model: page.app.monitorNames
                            delegate: FTab {
                                required property string modelData
                                required property int index
                                text: modelData; size: 12; accent: Style.cyan
                                active: page.session.monitorIndex === index
                                onClicked: page.session.setMonitor(index)
                            }
                        }
                    }
                }
                PixelButton { visible: details.state === 'installed'; width: parent.width; text: 'APLICAR'; fill: Style.cyan; enabled: page.app.canApply(); onClicked: page.apply() }
                PixelButton { visible: details.state !== 'installed'; width: parent.width; text: 'INSTALAR NA STEAM'; fill: Style.cyan; onClicked: page.install() }
                TextLink { visible: details.state === 'installed'; text: 'abrir na steam'; onClicked: page.openSteam(details.item.wid) }
                Text {
                    visible: details.state === 'waiting'
                    width: parent.width; wrapMode: Text.Wrap
                    text: 'inscreva-se na steam; o item aparece aqui quando o download terminar.'
                    color: Style.dim; font.family: Style.mono; font.pixelSize: 11
                }
                Column {
                    visible: details.state === 'expired'
                    width: parent.width; spacing: 8
                    Text { width: parent.width; wrapMode: Text.Wrap; text: 'a steam ainda não terminou.'; color: Style.pink; font.family: Style.mono; font.pixelSize: 11 }
                    TextLink { text: 'conferir de novo'; lineColor: Style.cyan; onClicked: page.app.recheck(details.item.wid) }
                }
            }
        }
    }
}
