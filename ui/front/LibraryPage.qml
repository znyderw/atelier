import QtQuick
import QtQuick.Controls.Basic

// 01 biblioteca: justified grid, details window, "em uso" bar.
FocusScope {
    id: page
    property var session
    property var app
    property var pending: ({})
    property string source: 'all'
    property string kind: 'all'
    property bool onlyFavorites: false
    property bool hideHeavy: false
    property string search: ''
    property var selected: null
    property int limit: 60
    property string choice: ''

    readonly property var all: session ? session.wallpapers : []
    readonly property var shown: all.filter(w =>
        (source === 'all' || (source === 'pc') === (w.origin !== 'Workshop')) &&
        (kind === 'all' || w.kind === kind) &&
        (!onlyFavorites || session.favorites[w.id]) &&
        (!hideHeavy || !(w.weight && w.weight.level === 'pesado')) &&
        (!search || w.name.toLowerCase().includes(search.toLowerCase())))
    readonly property int pcCount: all.filter(w => w.origin !== 'Workshop').length

    function selectFirst() { if (shown.length) pick(shown[0]) }
    function pick(item) {
        selected = item
        choice = (item && session.exceptions[item.id]) || ''
        page.forceActiveFocus()
    }
    function step(delta) {
        if (!shown.length) return
        var i = selected ? shown.findIndex(w => w.id === selected.id) : -1
        pick(shown[Math.max(0, Math.min(shown.length - 1, i + delta))])
    }
    function apply() {
        if (!selected || !app.canApply()) return
        if (choice && choice !== (session.exceptions[selected.id] || '')) session.setException(selected.id, choice)
        session.applyWallpaper(selected.id)
        if (!app.live) app.tell('demonstração: o wallpaper só mudou aqui.')
    }
    onShownChanged: if (selected && !shown.some(w => w.id === selected.id)) selected = null

    Keys.onPressed: function(event) {
        if (event.key === Qt.Key_Escape && selected) { selected = null; event.accepted = true }
        else if (event.key === Qt.Key_Right) { step(1); event.accepted = true }
        else if (event.key === Qt.Key_Left) { step(-1); event.accepted = true }
        else if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && selected) { apply(); event.accepted = true }
        else if (event.text === '/') { searchField.forceActiveFocus(); event.accepted = true }
    }

    // ---------- filter row ----------
    Item {
        id: filters
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        height: 42
        Row {
            anchors.verticalCenter: parent.verticalCenter; spacing: 26
            FTab { text: 'todos'; count: String(page.all.length); active: page.source === 'all'; onClicked: page.source = 'all' }
            FTab { text: 'meu pc'; count: String(page.pcCount); active: page.source === 'pc'; onClicked: page.source = 'pc' }
            FTab { text: 'workshop'; count: String(page.all.length - page.pcCount); active: page.source === 'workshop'; onClicked: page.source = 'workshop' }
        }
        Row {
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 26
            TextField {
                id: searchField
                width: 150; height: 30
                placeholderText: 'buscar'; placeholderTextColor: Style.muted
                color: Style.fg; font.family: Style.mono; font.pixelSize: 12
                leftPadding: 0
                background: Rectangle { color: 'transparent'; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: searchField.activeFocus ? Style.accent : Style.border } }
                onTextChanged: page.search = text
                Keys.onEscapePressed: { text = ''; page.forceActiveFocus() }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: 'filtros' + (page.kind !== 'all' || page.onlyFavorites || page.hideHeavy ? ' •' : '')
                color: filterMouse.containsMouse || filterMenu.visible ? Style.fg : Style.muted; font.family: Style.mono; font.pixelSize: 12
                MouseArea { id: filterMouse; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: filterMenu.popup(parent, 0, parent.height + 10) }
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Style.line }
    }
    PixelMenu {
        id: filterMenu
        Action { text: (page.kind === 'all' ? '■ ' : '□ ') + 'todos os tipos'; onTriggered: page.kind = 'all' }
        Action { text: (page.kind === 'Estático' ? '■ ' : '□ ') + 'imagens'; onTriggered: page.kind = 'Estático' }
        Action { text: (page.kind === 'Cena' ? '■ ' : '□ ') + 'cenas'; onTriggered: page.kind = 'Cena' }
        Action { text: (page.kind === 'Vídeo' ? '■ ' : '□ ') + 'vídeos'; onTriggered: page.kind = 'Vídeo' }
        MenuSeparator { contentItem: Rectangle { implicitHeight: 1; color: Style.line } }
        Action { text: (page.onlyFavorites ? '■ ' : '□ ') + 'só favoritos'; onTriggered: page.onlyFavorites = !page.onlyFavorites }
        Action { text: (page.hideHeavy ? '■ ' : '□ ') + 'esconder pesados'; onTriggered: page.hideHeavy = !page.hideHeavy }
    }

    // ---------- grid ----------
    Flickable {
        id: flick
        WheelScroll { flick: flick; step: 480 }
        anchors.left: parent.left; anchors.top: filters.bottom; anchors.topMargin: 18; anchors.bottom: parent.bottom
        width: parent.width - (page.selected ? details.width + 30 : 0)
        contentWidth: width; contentHeight: grid.height + 100
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {
            width: 6; policy: ScrollBar.AsNeeded
            background: Item {}
            contentItem: Rectangle { implicitWidth: 4; color: Style.border }
        }
        onContentYChanged: if (contentY + height > contentHeight - 400 && page.limit < page.shown.length) page.limit += 60
        CardGrid {
            id: grid
            x: 4; y: 4; width: flick.width - 12
            items: page.shown.slice(0, page.limit)
            selectedId: page.selected ? page.selected.id : ''
            favorites: page.session ? page.session.favorites : ({})
            badgeFor: function(item) { var peso = Style.weightBadge(item); return Style.kindBadge(item.kind) + (peso ? ' · ' + peso : '') }
            resolve: function(source) { return page.app.asset(source) }
            onPicked: function(item) { page.pick(item) }
            onContext: function(item) { menu.item = item; menu.popup() }
        }
        Text {
            visible: page.shown.length === 0
            y: 60; width: flick.width; horizontalAlignment: Text.AlignHCenter
            text: page.all.length ? 'nada encontrado. tente outro nome ou limpe os filtros.' : 'carregando a biblioteca…'
            color: Style.muted; font.family: Style.mono; font.pixelSize: 12
        }
    }

    PixelMenu {
        id: menu
        property var item: ({})
        Action { text: page.session && page.session.favorites[menu.item.id] ? 'tirar dos favoritos' : 'favoritar'; onTriggered: page.session.toggleFavorite(menu.item.id) }
        Action { text: 'detalhes'; onTriggered: page.pick(menu.item) }
        Action {
            text: menu.item.origin === 'Workshop' ? 'abrir na steam' : 'remover da biblioteca…'
            enabled: menu.item.origin === 'Workshop' || !!menu.item.managed
            onTriggered: {
                if (menu.item.origin === 'Workshop') page.openSteam(menu.item.id)
                else { removeDialog.item = menu.item; removeDialog.open() }
            }
        }
        Action {
            text: menu.item.origin === 'Workshop' ? 'remover…' : ''
            onTriggered: page.askWorkshopRemoval(menu.item)
        }
    }
    function workshopNumber(id) { var n = String(id).replace(/^workshop:/, ''); return /^\d+$/.test(n) ? n : '' }
    function openSteam(id) { var n = workshopNumber(id); if (n) Qt.openUrlExternally('steam://url/CommunityFilePage/' + n) }
    function askWorkshopRemoval(item) {
        session.workshopRemovable(item.id, function(result, error) {
            if (error || !result || !result.ok) { app.tell(error || 'não foi possível remover agora.'); return }
            workshopRemoveDialog.item = item; workshopRemoveDialog.open()
        })
    }
    PixelDialog {
        id: workshopRemoveDialog
        property var item: ({})
        title: 'remover'
        message: 'Para remover "' + (item.name || '') + '", cancele a inscrição na página da Steam que vai abrir. A Steam apaga os arquivos e o item some daqui.'
        okText: 'ABRIR NA STEAM'
        onAccepted: { page.openSteam(item.id); var n = page.workshopNumber(item.id); if (n) page.app.addPending(n, 'remove') }
    }
    PixelDialog {
        id: removeDialog
        property var item: ({})
        title: 'remover'
        message: 'Remover "' + (item.name || '') + '" da biblioteca do Atelier? O arquivo vai para a lixeira recuperável.'
        okText: 'REMOVER'
        onAccepted: page.session.removeWallpaper(item.id)
    }

    // ---------- details ----------
    PixelPanel {
        id: details
        visible: page.selected !== null
        anchors.right: parent.right; anchors.top: filters.bottom; anchors.topMargin: 18; anchors.rightMargin: 6
        width: 330
        height: Math.min(30 + detailColumn.implicitHeight + 30, page.height - filters.height - 18 - 70)
        title: 'detalhes'
        closable: true
        onClosed: page.selected = null
        readonly property var item: page.selected || ({})
        Sampler { id: sampler; source: page.selected ? String(page.app.asset(page.selected.image || '')) : '' }
        Flickable {
            id: detailScroll
            WheelScroll { flick: detailScroll; step: 280 }
            anchors.fill: parent; clip: true; boundsBehavior: Flickable.StopAtBounds
            contentHeight: detailColumn.implicitHeight + 30
            Column {
                id: detailColumn
                x: 14; y: 14; width: parent.width - 28; spacing: 18
                Rectangle {
                    width: parent.width; height: 170; color: Style.tileFill; border.width: 1; border.color: Style.tileBorder; clip: true
                    Image { anchors.fill: parent; anchors.margins: 1; source: page.app.asset(details.item.image || ''); fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.height: 340 }
                }
                Column {
                    width: parent.width; spacing: 6
                    Text { width: parent.width; text: details.item.name || ''; textFormat: Text.PlainText; elide: Text.ElideRight; color: Style.fg; font.family: Style.sans; font.pixelSize: 19; font.weight: Font.DemiBold }
                    Text {
                        width: parent.width; elide: Text.ElideRight
                        text: Style.originLabel(details.item.origin) + ' / ' + (details.item.kind === 'Estático' ? 'imagem' : String(details.item.kind || '').toLowerCase()) +
                              (page.app.currentId === details.item.id ? ' / em uso' : '')
                        color: Style.muted; font.family: Style.mono; font.pixelSize: 11
                    }
                    Text {
                        width: parent.width; wrapMode: Text.WordWrap; textFormat: Text.PlainText
                        visible: text !== ''
                        text: details.item.theme ? 'tema: ' + details.item.theme
                            : details.item.themeRemoved ? 'tema: removido. some da biblioteca quando você trocar de tema' : ''
                        color: Style.muted; font.family: Style.mono; font.pixelSize: 11
                    }
                    Text {
                        width: parent.width; wrapMode: Text.WordWrap; textFormat: Text.PlainText
                        visible: text !== ''; text: Style.weightLine(details.item)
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
                                width: (detailColumn.width - 24) / 5; height: 30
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
                                text: modelData; size: 12
                                active: page.session.monitorIndex === index
                                onClicked: page.session.setMonitor(index)
                            }
                        }
                    }
                }
                Column {
                    width: parent.width; spacing: 2
                    Text { text: 'tema ao aplicar'; color: Style.muted; font.family: Style.mono; font.pixelSize: 11; bottomPadding: 2 }
                    Repeater {
                        model: [
                            { key: 'Cores do wallpaper', label: 'combinar com o wallpaper' },
                            { key: 'Manter cores atuais', label: 'manter ' + (page.app.activeThemeLabel || 'as cores atuais') },
                            { key: 'other', label: page.choice.indexOf('Paleta: ') === 0 ? 'tema ' + page.choice.slice(8) : 'escolher outro…' }
                        ]
                        delegate: Item {
                            required property var modelData
                            readonly property bool on: modelData.key === 'other' ? page.choice.indexOf('Paleta: ') === 0 || page.choice === 'Minha paleta default' : page.choice === modelData.key
                            width: detailColumn.width; height: 34
                            Rectangle { id: dot; anchors.verticalCenter: parent.verticalCenter; x: 2; width: 11; height: 11; border.width: 1; border.color: parent.on ? Style.fg : Style.option; color: parent.on ? Style.accent : 'transparent' }
                            Text { anchors.verticalCenter: parent.verticalCenter; anchors.left: dot.right; anchors.leftMargin: 10; text: modelData.label; textFormat: Text.PlainText; color: parent.on ? Style.fg : Style.option; font.family: Style.sans; font.pixelSize: 13 }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: { if (modelData.key === 'other') themeMenu.popup(); else page.choice = modelData.key }
                            }
                        }
                    }
                    Text {
                        visible: page.choice === ''
                        text: 'sem escolha: segue o padrão (' + (page.session ? page.session.globalPolicy.toLowerCase() : '') + ')'
                        width: parent.width; wrapMode: Text.Wrap
                        color: Style.dim; font.family: Style.mono; font.pixelSize: 11
                    }
                }
                PixelButton {
                    width: parent.width
                    text: 'APLICAR'
                    enabled: page.app.canApply()
                    onClicked: page.apply()
                }
                Text {
                    visible: page.app.live && !page.session.desktopEnabled
                    width: parent.width; wrapMode: Text.Wrap
                    text: 'modo leitura: abra pelo atalho do Atelier para aplicar.'
                    color: Style.dim; font.family: Style.mono; font.pixelSize: 11
                }
            }
        }
    }
    PixelMenu {
        id: themeMenu
        Instantiator {
            model: page.session ? page.session.themes : []
            delegate: Action {
                required property var modelData
                text: modelData.name
                onTriggered: page.choice = modelData.id === 'default' ? 'Minha paleta default' : 'Paleta: ' + modelData.id
            }
            onObjectAdded: function(index, object) { themeMenu.insertAction(index, object) }
            onObjectRemoved: function(index, object) { themeMenu.removeAction(object) }
        }
    }

    // ---------- em uso ----------
    Rectangle {
        id: usingBar
        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        height: 54
        color: Style.panel; border.width: 1; border.color: Style.border
        readonly property var item: page.app.currentWallpaper
        Row {
            anchors.left: parent.left; anchors.leftMargin: 8; anchors.verticalCenter: parent.verticalCenter
            spacing: 16
            Rectangle {
                width: 50; height: 36; color: Style.tileFill; border.width: 1; border.color: Style.fg; clip: true
                Image { anchors.fill: parent; anchors.margins: 1; source: usingBar.item ? page.app.asset(usingBar.item.image) : ''; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.height: 72 }
            }
            Text { anchors.verticalCenter: parent.verticalCenter; text: 'EM USO'; color: Style.pink; font.family: Style.pixel; font.pixelSize: 10 }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: usingBar.item ? usingBar.item.name : 'nenhum wallpaper do atelier'
                textFormat: Text.PlainText; color: Style.fg; font.family: Style.sans; font.pixelSize: 14; font.weight: Font.Medium
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: (page.app.monitorNames[page.session ? page.session.monitorIndex : 0] || '') + (page.app.activeThemeLabel ? '  ·  tema ' + page.app.activeThemeLabel : '')
                color: Style.muted; font.family: Style.mono; font.pixelSize: 12
            }
            Row {
                anchors.verticalCenter: parent.verticalCenter; spacing: 4
                Repeater {
                    model: page.app.activeTheme ? page.app.activeTheme.colors : []
                    delegate: Rectangle { required property string modelData; required property int index; width: 12; height: 12; color: modelData; border.width: index === 0 ? 1 : 0; border.color: Style.fg }
                }
            }
        }
        TextLink {
            anchors.right: parent.right; anchors.rightMargin: 16; anchors.verticalCenter: parent.verticalCenter
            text: 'editar tema'
            onClicked: page.app.activeTheme ? page.app.editTheme(page.app.activeTheme.id) : page.app.navigate(2)
        }
    }
}
