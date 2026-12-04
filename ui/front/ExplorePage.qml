import QtQuick
import QtQuick.Controls.Basic

// 02 explorar: Wallhaven search with previews only. The full image is
// downloaded by the backend only when the user saves or applies it.
FocusScope {
    id: page
    property var session
    property var app
    property bool active: false
    property string source: 'wallhaven'
    property string mode: 'toplist'
    property string query: ''
    property bool landscape: true
    property bool hd: true
    property var items: []
    property int pageNumber: 0
    property int lastPage: 1
    property bool loading: false
    property string error: ''
    property string seed: ''
    property int requestId: 0
    property var request: null
    property var selected: null
    property bool started: false

    readonly property var owned: {
        var set = {}
        for (var w of (session ? session.wallpapers : [])) {
            var m = /^wallhaven-([a-z0-9]+)$/.exec(w.name)
            if (m) set[m[1]] = true
        }
        return set
    }

    onActiveChanged: if (active && !started) { started = true; reload() }

    function selectFirst() { if (items.length) selected = items[0] }
    function setMode(value) { mode = value; reload() }
    function reload() { selected = null; items = []; pageNumber = 0; lastPage = 1; fetch(true) }

    function parse(d) {
        if (!d || typeof d !== 'object') return null
        var id = String(d.id || ''), thumb = d.thumbs ? String(d.thumbs.large || '') : '', full = String(d.path || '')
        var x = Number(d.dimension_x), y = Number(d.dimension_y), category = String(d.category || '')
        if (!/^[a-z0-9]{1,12}$/.test(id)) return null
        if (!/^https:\/\/th\.wallhaven\.cc\/lg\/[a-z0-9]{2}\/[a-z0-9]+\.(jpg|png)$/.test(thumb)) return null
        if (!/^https:\/\/w\.wallhaven\.cc\/full\/[a-z0-9]{2}\/wallhaven-[a-z0-9]+\.(jpg|png)$/.test(full)) return null
        if (!(x > 0 && y > 0 && x < 100000 && y < 100000)) return null
        if (['general', 'anime', 'people'].indexOf(category) < 0) category = 'general'
        return { id: 'wh:' + id, wid: id, ar: x / y, res: x + 'x' + y, thumb: thumb, full: full, category: category,
                 url: 'https://wallhaven.cc/w/' + id, name: '#' + id + ' · ' + category }
    }

    function fetch(reset) {
        if (loading || source !== 'wallhaven') return
        if (!reset && pageNumber >= lastPage) return
        var next = reset ? 1 : pageNumber + 1
        if (reset && mode === 'random') seed = Math.random().toString(36).slice(2, 8).replace(/[^a-z0-9]/g, 'a')
        var params = ['purity=100', 'categories=111', 'sorting=' + mode, 'page=' + next]
        if (mode === 'toplist') params.push('topRange=1M')
        if (mode === 'random' && seed) params.push('seed=' + seed)
        if (query.trim()) params.push('q=' + encodeURIComponent(query.trim().slice(0, 100)))
        if (landscape) params.push('ratios=landscape')
        if (hd) params.push('atleast=1920x1080')
        var xhr = new XMLHttpRequest(), token = ++requestId
        request = xhr; loading = true; error = ''
        xhr.onreadystatechange = function() {
            if (xhr.readyState !== XMLHttpRequest.DONE || token !== page.requestId) return
            page.loading = false; guard.stop()
            if (xhr.status !== 200) {
                page.error = xhr.status === 429 ? 'muitas buscas seguidas. espere alguns segundos.' : 'não foi possível falar com o wallhaven (' + xhr.status + ').'
                return
            }
            if (xhr.responseText.length > 2000000) { page.error = 'resposta grande demais.'; return }
            var doc
            try { doc = JSON.parse(xhr.responseText) } catch (e) { page.error = 'resposta inválida do wallhaven.'; return }
            var got = (Array.isArray(doc.data) ? doc.data.slice(0, 64) : []).map(page.parse).filter(Boolean)
            page.items = reset ? got : page.items.concat(got)
            page.pageNumber = next
            page.lastPage = Math.max(next, Math.min(Number(doc.meta && doc.meta.last_page) || next, 500))
        }
        xhr.open('GET', 'https://wallhaven.cc/api/v1/search?' + params.join('&'))
        xhr.send()
        guard.restart()
    }
    Timer {
        id: guard; interval: 12000
        onTriggered: if (page.loading) { page.requestId++; page.loading = false; page.error = 'o wallhaven não respondeu a tempo.'; if (page.request) page.request.abort() }
    }
    function save(apply) {
        if (!selected) return
        if (!app.live) { app.tell('demonstração: nada é baixado.'); return }
        if (apply && !app.canApply()) return
        session.saveWallhaven(selected.full, apply ? (app.monitorNames[session.monitorIndex] || '') : '')
        app.tell(apply ? 'baixando e aplicando…' : 'baixando para a biblioteca…')
    }

    Keys.onPressed: function(event) {
        if (event.key === Qt.Key_Escape && selected) { selected = null; event.accepted = true }
        else if (event.text === '/') { searchField.forceActiveFocus(); event.accepted = true }
    }

    // ---------- filter row ----------
    Item {
        id: filters
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        height: 42
        Row {
            anchors.verticalCenter: parent.verticalCenter; spacing: 26
            FTab { text: 'wallhaven'; active: page.source === 'wallhaven'; accent: Style.cyan; onClicked: page.source = 'wallhaven' }
            FTab { text: 'workshop'; active: page.source === 'workshop'; accent: Style.cyan; onClicked: { page.source = 'workshop'; page.selected = null } }
            Text { visible: page.source === 'wallhaven'; text: '//'; color: Style.dim; font.family: Style.mono; font.pixelSize: 12 }
            FTab { visible: page.source === 'wallhaven'; text: 'populares'; active: page.mode === 'toplist'; accent: 'transparent'; onClicked: page.setMode('toplist') }
            FTab { visible: page.source === 'wallhaven'; text: 'recentes'; active: page.mode === 'date_added'; accent: 'transparent'; onClicked: page.setMode('date_added') }
            FTab { visible: page.source === 'wallhaven'; text: 'aleatórios'; active: page.mode === 'random'; accent: 'transparent'; onClicked: page.setMode('random') }
        }
        Row {
            visible: page.source === 'wallhaven'
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 26
            TextField {
                id: searchField
                width: 210; height: 30
                placeholderText: 'buscar no wallhaven'; placeholderTextColor: Style.muted
                color: Style.fg; font.family: Style.mono; font.pixelSize: 12; leftPadding: 0
                maximumLength: 100
                background: Rectangle { color: 'transparent'; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: searchField.activeFocus ? Style.cyan : Style.border } }
                onAccepted: { page.query = text; page.reload() }
                Keys.onEscapePressed: { if (text) { text = ''; page.query = ''; page.reload() } page.forceActiveFocus() }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: 'filtros'; color: exploreFilter.containsMouse || filterMenu.visible ? Style.fg : Style.muted; font.family: Style.mono; font.pixelSize: 12
                MouseArea { id: exploreFilter; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: filterMenu.popup(parent, 0, parent.height + 10) }
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Style.line }
    }
    PixelMenu {
        id: filterMenu
        Action { text: (page.landscape ? '■ ' : '□ ') + 'só paisagem'; onTriggered: { page.landscape = !page.landscape; page.reload() } }
        Action { text: (page.hd ? '■ ' : '□ ') + 'pelo menos 1920x1080'; onTriggered: { page.hd = !page.hd; page.reload() } }
    }

    // ---------- grid ----------
    Flickable {
        id: flick
        WheelScroll { flick: flick; step: 480 }
        visible: page.source === 'wallhaven'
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
            selectedId: page.selected ? page.selected.id : ''
            badgeFor: function(item) { return item.res }
            badgeRightFor: function(item) { return page.owned[item.wid] ? '✓ na biblioteca' : '' }
            onPicked: function(item) { page.selected = item; page.forceActiveFocus() }
            onContext: function(item) { Qt.openUrlExternally(item.url) }
        }
        Text {
            id: footer
            anchors.top: grid.bottom; anchors.topMargin: 22; x: 4
            width: flick.width - 12; wrapMode: Text.Wrap
            text: page.error ? page.error : page.loading ? 'carregando…' : page.items.length === 0 && page.started ? 'nada encontrado.' :
                  page.pageNumber >= page.lastPage && page.items.length ? 'fim dos resultados.' : '24 por página, as próximas carregam ao chegar no fim'
            color: page.error ? Style.pink : Style.dim; font.family: Style.mono; font.pixelSize: 11
            MouseArea { anchors.fill: parent; enabled: page.error !== ''; cursorShape: Qt.PointingHandCursor; onClicked: page.items.length ? page.fetch(false) : page.reload() }
        }
    }

    // ---------- workshop (next step) ----------
    PixelPanel {
        visible: page.source === 'workshop'
        anchors.top: filters.bottom; anchors.topMargin: 40; anchors.horizontalCenter: parent.horizontalCenter
        width: 520; height: 30 + workshopText.implicitHeight + 60
        title: 'workshop'
        Column {
            id: workshopText
            x: 18; y: 18; width: parent.width - 36; spacing: 14
            Text {
                width: parent.width; wrapMode: Text.Wrap
                text: 'A busca no Workshop usa a sua chave da Steam e chega na próxima etapa. Por enquanto dá para navegar no Wallhaven aqui, ou abrir o Workshop na Steam.'
                color: Style.soft; font.family: Style.sans; font.pixelSize: 14; lineHeight: 1.3
            }
            TextLink { text: 'abrir o workshop na steam'; lineColor: Style.cyan; onClicked: Qt.openUrlExternally('steam://openurl/https://steamcommunity.com/app/431960/workshop/') }
        }
    }

    // ---------- details ----------
    PixelPanel {
        id: details
        visible: page.selected !== null && page.source === 'wallhaven'
        anchors.right: parent.right; anchors.top: filters.bottom; anchors.topMargin: 18; anchors.rightMargin: 6
        width: 330
        height: Math.min(30 + column.implicitHeight + 30, page.height - filters.height - 18)
        title: 'wallhaven'
        closable: true
        onClosed: page.selected = null
        readonly property var item: page.selected || ({})
        Sampler { id: sampler; source: page.selected ? page.selected.thumb : '' }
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
                    Image { anchors.fill: parent; anchors.margins: 1; source: details.item.thumb || ''; fillMode: Image.PreserveAspectCrop; asynchronous: true }
                }
                Column {
                    width: parent.width; spacing: 6
                    Text { text: details.item.wid ? '#' + details.item.wid : ''; color: Style.fg; font.family: Style.sans; font.pixelSize: 19; font.weight: Font.DemiBold }
                    Text {
                        text: 'wallhaven / ' + (details.item.res || '') + ' / ' + (details.item.category || '') + (page.owned[details.item.wid] ? ' / na biblioteca' : '')
                        color: Style.muted; font.family: Style.mono; font.pixelSize: 11
                    }
                }
                Column {
                    width: parent.width; spacing: 8
                    Text { text: 'cores'; color: Style.muted; font.family: Style.mono; font.pixelSize: 11 }
                    Row {
                        spacing: 6
                        Repeater {
                            model: sampler.colors.length ? sampler.colors : 5
                            delegate: Rectangle {
                                required property var modelData
                                width: (column.width - 24) / 5; height: 30
                                color: typeof modelData === 'string' ? modelData : Style.tileFill
                                border.width: 1; border.color: Style.fg
                            }
                        }
                    }
                }
                Column {
                    visible: page.app.monitorNames.length > 1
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
                PixelButton { width: parent.width; text: 'APLICAR'; fill: Style.cyan; enabled: page.app.canApply(); onClicked: page.save(true) }
                Row {
                    width: parent.width; spacing: 18
                    PixelButton { text: 'Só salvar'; primary: false; enabled: !page.owned[details.item.wid]; onClicked: page.save(false) }
                    TextLink { anchors.verticalCenter: parent.verticalCenter; text: 'abrir no wallhaven'; onClicked: Qt.openUrlExternally(details.item.url) }
                }
                Text {
                    width: parent.width; wrapMode: Text.Wrap
                    text: 'só a prévia foi carregada. a imagem inteira é baixada ao aplicar ou salvar.'
                    color: Style.dim; font.family: Style.mono; font.pixelSize: 11
                }
            }
        }
    }
}
