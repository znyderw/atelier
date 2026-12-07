import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs

// 03 temas: theme cards and the palette editor window.
FocusScope {
    id: page
    property var session
    property var app
    property string filter: 'all'
    property string search: ''
    property string editing: ''      // theme id, or '__new' for a palette extracted from the wallpaper
    property bool showAll: false
    property string editKey: ''

    readonly property var themes: session ? session.themes.filter(t =>
        (filter === 'all' || (filter === 'system') === (t.origin === 'Sistema')) &&
        (!search || t.name.toLowerCase().includes(search.toLowerCase()))) : []
    readonly property var palette: session ? session.palette : ({})
    // Until a card is picked, the editor shows the theme the backend has loaded.
    readonly property string current: editing || (session ? session.sourceTheme : '')
    readonly property var editingTheme: session ? session.themes.find(t => t.id === current) || null : null
    readonly property var mainKeys: [['accent', 'destaque'], ['background', 'fundo'], ['foreground', 'texto'], ['red', 'erro']]

    function color(key, fallback) { return palette && palette[key] ? palette[key] : fallback }
    function select(id) {
        var item = session.themes.find(t => t.id === id)
        if (!item) return
        editing = id
        session.loadTheme(item)
    }
    function tag(t) {
        if (session.activeTheme === t.id) return 'em uso'
        if (t.origin === 'Sistema') return 'sistema'
        if (/^Paleta [0-9a-f]{8}$/.test(t.name)) return 'do wallpaper'
        return 'meu'
    }
    function apply() {
        if (!app.canApply()) return
        if (session.dirty) { app.tell('salve a paleta como um tema novo antes de aplicar.'); saveDialog.open(); return }
        var id = current && current !== '__new' ? current : ''
        if (!id) return
        session.setTheme(id)
        if (!app.live) app.tell('demonstração: o tema só mudou aqui.')
    }

    // ---------- filter row ----------
    Item {
        id: filters
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        height: 42
        Row {
            anchors.verticalCenter: parent.verticalCenter; spacing: 26
            FTab { text: 'todos'; accent: Style.pink; active: page.filter === 'all'; onClicked: page.filter = 'all' }
            FTab { text: 'meus'; accent: Style.pink; active: page.filter === 'mine'; onClicked: page.filter = 'mine' }
            FTab { text: 'do sistema'; accent: Style.pink; active: page.filter === 'system'; onClicked: page.filter = 'system' }
        }
        Row {
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 26
            TextField {
                id: searchField
                width: 150; height: 30
                placeholderText: 'buscar'; placeholderTextColor: Style.muted
                color: Style.fg; font.family: Style.mono; font.pixelSize: 12; leftPadding: 0
                background: Rectangle { color: 'transparent'; Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: searchField.activeFocus ? Style.pink : Style.border } }
                onTextChanged: page.search = text
            }
            PixelButton {
                anchors.verticalCenter: parent.verticalCenter
                height: 30; primary: false; text: '+ do wallpaper atual'
                enabled: !!page.app.currentWallpaper
                onClicked: { page.editing = '__new'; page.session.extract(page.app.currentWallpaper.id) }
            }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Style.line }
    }

    // ---------- cards ----------
    Flickable {
        id: flick
        WheelScroll { flick: flick; step: 480 }
        anchors.left: parent.left; anchors.top: filters.bottom; anchors.topMargin: 22; anchors.bottom: parent.bottom
        width: parent.width - editor.width - 36
        contentWidth: width; contentHeight: cards.implicitHeight + 20
        clip: true; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {
            width: 6; policy: ScrollBar.AsNeeded
            background: Item {}
            contentItem: Rectangle { implicitWidth: 4; color: Style.border }
        }
        GridLayout {
            id: cards
            x: 4; y: 4; width: flick.width - 14
            columns: width > 760 ? 3 : 2
            columnSpacing: 16; rowSpacing: 16
            uniformCellWidths: true
            Repeater {
                model: page.themes
                delegate: Item {
                    id: card
                    required property var modelData
                    readonly property bool inUse: page.session.activeTheme === modelData.id
                    Layout.fillWidth: true
                    implicitHeight: 172
                    Rectangle {
                        anchors.fill: parent; anchors.margins: -4; color: 'transparent'; border.width: 2; border.color: Style.pink
                        visible: cardMouse.containsMouse || page.current === card.modelData.id
                    }
                    Rectangle {
                        anchors.fill: parent
                        color: Style.panel; border.width: 1; border.color: card.inUse ? Style.cyan : Style.tileBorder
                        Rectangle {
                            x: 10; y: 10; width: parent.width - 20; height: 100
                            color: card.modelData.colors[0]; border.width: 1; border.color: Style.tileBorder
                            Rectangle { x: 12; y: 12; width: parent.width * 0.58; height: 6; color: card.modelData.colors[1] }
                        }
                        Text { x: 10; y: 120; width: parent.width - 30 - tagText.width; elide: Text.ElideRight; text: card.modelData.name; textFormat: Text.PlainText; color: Style.fg; font.family: Style.sans; font.pixelSize: 14; font.weight: Font.Medium }
                        Text { id: tagText; anchors.right: parent.right; anchors.rightMargin: 10; y: 123; text: page.tag(card.modelData); color: card.inUse ? Style.cyan : Style.muted; font.family: Style.mono; font.pixelSize: 11 }
                        Row {
                            x: 10; y: 146; spacing: 4
                            Repeater {
                                model: card.modelData.colors
                                delegate: Rectangle { required property string modelData; required property int index; width: 14; height: 14; color: modelData; border.width: index === 0 ? 1 : 0; border.color: Style.fg }
                            }
                        }
                    }
                    MouseArea {
                        id: cardMouse
                        anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        onClicked: function(event) {
                            if (event.button === Qt.RightButton) { themeMenu.item = card.modelData; themeMenu.popup() }
                            else page.select(card.modelData.id)
                        }
                    }
                }
            }
        }
    }

    PixelMenu {
        id: themeMenu
        property var item: ({})
        Action { text: 'editar'; onTriggered: page.select(themeMenu.item.id) }
        Action { text: 'duplicar…'; onTriggered: { nameDialog.mode = 'duplicate'; nameDialog.name = themeMenu.item.name + ' cópia'; nameDialog.open() } }
        Action { text: 'renomear…'; enabled: !themeMenu.item.protected; onTriggered: { nameDialog.mode = 'rename'; nameDialog.name = themeMenu.item.name; nameDialog.open() } }
        Action { text: themeMenu.item.origin === 'Personalizado' && !!themeMenu.item.protected ? 'remover…' : ''; enabled: page.session.activeTheme !== themeMenu.item.id; onTriggered: removeDialog.open() }
        Action { text: 'excluir…'; enabled: !themeMenu.item.protected && page.session.activeTheme !== themeMenu.item.id; onTriggered: deleteDialog.open() }
    }
    PixelDialog {
        id: nameDialog
        property string mode: 'rename'
        title: mode === 'rename' ? 'renomear tema' : 'duplicar tema'
        askName: true; okText: 'SALVAR'
        onAccepted: {
            var n = name.trim()
            if (page.session.themes.some(t => t.name.toLowerCase() === n.toLowerCase() && (mode !== 'rename' || t.id !== themeMenu.item.id))) { page.app.tell('esse nome já existe.'); return }
            if (mode === 'rename') page.session.renameTheme(themeMenu.item, n); else page.session.duplicateTheme(themeMenu.item, n)
        }
    }
    PixelDialog {
        id: deleteDialog
        title: 'excluir tema'
        message: 'Mover "' + (themeMenu.item.name || '') + '" para a lixeira recuperável?'
        okText: 'EXCLUIR'
        onAccepted: page.session.removeTheme(themeMenu.item.id)
    }
    PixelDialog {
        id: removeDialog
        title: 'remover tema'
        message: 'Remover o tema "' + (themeMenu.item.name || '') + '"? A pasta vai para a lixeira do Atelier.'
        okText: 'REMOVER'
        onAccepted: page.session.removeUserTheme(themeMenu.item.id)
    }
    PixelDialog {
        id: saveDialog
        title: 'salvar como'
        askName: true; okText: 'SALVAR'
        onOpened: if (!name) name = page.current === '__new' ? 'Minha paleta' : (page.editingTheme ? page.editingTheme.name + ' editado' : 'Meu tema')
        onAccepted: {
            var n = name.trim()
            if (page.session.themes.some(t => t.name.toLowerCase() === n.toLowerCase())) { page.app.tell('esse nome já existe.'); return }
            page.session.saveTheme(n)
            name = ''
        }
    }
    ColorDialog { id: colorDialog; title: 'cor · ' + page.editKey; onAccepted: page.session.editColor(page.editKey, selectedColor.toString()) }

    component ColorRow: Item {
        id: row
        property string key: ''
        property string label: ''
        property string value: ''
        signal pick()
        signal edit(string text)
        height: 26
        Rectangle {
            id: swatch
            width: 24; height: 24; anchors.verticalCenter: parent.verticalCenter
            color: row.value || '#000000'; border.width: 1; border.color: Style.fg
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: row.pick() }
        }
        Text { anchors.left: swatch.right; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter; text: row.label; textFormat: Text.PlainText; color: Style.fg; font.family: Style.sans; font.pixelSize: 13; elide: Text.ElideRight; width: parent.width - 34 - hex.width - 8 }
        TextInput {
            id: hex
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
            width: 62; horizontalAlignment: Text.AlignRight
            text: row.value
            color: activeFocus ? Style.fg : Style.muted; font.family: Style.mono; font.pixelSize: 11
            maximumLength: 7; selectByMouse: true
            onEditingFinished: if (text !== row.value) { var t = text; text = Qt.binding(function() { return row.value }); row.edit(t) }
        }
    }
    function pickColor(key) { editKey = key; colorDialog.selectedColor = color(key, '#000000'); colorDialog.open() }
    function editHex(key, text) { if (!session.editColor(key, text)) app.tell('cor inválida. use #rrggbb.') }

    // ---------- editor ----------
    PixelPanel {
        id: editor
        anchors.right: parent.right; anchors.top: filters.bottom; anchors.topMargin: 22; anchors.rightMargin: 6
        width: 420
        height: Math.min(parent.height - filters.height - 34, 30 + editorScroll.contentHeight + 4)
        title: 'editor / ' + (page.current === '__new' ? 'nova paleta' : page.editingTheme ? page.editingTheme.name : '—') + (page.session && page.session.dirty ? ' *' : '')
        Flickable {
            id: editorScroll
            WheelScroll { flick: editorScroll; step: 280 }
            anchors.fill: parent
            contentHeight: editorColumn.implicitHeight + 32
            clip: true; boundsBehavior: Flickable.StopAtBounds
            Column {
                id: editorColumn
                x: 16; y: 16; width: parent.width - 32; spacing: 18
                Rectangle {
                    width: parent.width; height: 140; border.width: 1; border.color: Style.tileBorder
                    gradient: Gradient {
                        GradientStop { position: 0; color: page.color('background', '#222222') }
                        GradientStop { position: 1; color: Qt.darker(page.color('background', '#222222'), 1.5) }
                    }
                    Rectangle {
                        anchors.fill: parent; anchors.margins: 12
                        color: Qt.alpha(page.color('background', '#222222'), 0.85)
                        border.width: 1; border.color: Qt.alpha(page.color('accent', '#888888'), 0.6)
                        Column {
                            x: 10; y: 10; spacing: 4
                            Row {
                                Text { text: '❯ '; color: page.color('accent', '#888888'); font.family: Style.mono; font.pixelSize: 11 }
                                Text { text: 'fastfetch'; color: page.color('foreground', '#dddddd'); font.family: Style.mono; font.pixelSize: 11 }
                            }
                            Text { text: 'omarchy / seu espaço, suas cores'; color: page.color('foreground', '#dddddd'); font.family: Style.mono; font.pixelSize: 11 }
                            Row {
                                topPadding: 4
                                Repeater {
                                    model: ['red', 'green', 'yellow', 'blue', 'magenta', 'cyan']
                                    delegate: Rectangle { required property string modelData; width: 14; height: 10; color: page.color(modelData, 'transparent') }
                                }
                            }
                        }
                    }
                }
                Column {
                    width: parent.width; spacing: 10
                    Item {
                        width: parent.width; height: extract.height
                        Text { text: 'cores principais'; color: Style.muted; font.family: Style.mono; font.pixelSize: 11 }
                        TextLink {
                            id: extract
                            anchors.right: parent.right
                            text: 'extrair do wallpaper'; color: Style.cyan; lineColor: Style.cyan; font.pixelSize: 11
                            enabled: !!page.app.currentWallpaper
                            onClicked: { page.editing = '__new'; page.session.extract(page.app.currentWallpaper.id) }
                        }
                    }
                    Grid {
                        columns: 2; columnSpacing: 16; rowSpacing: 10; width: parent.width
                        Repeater {
                            model: page.mainKeys
                            delegate: ColorRow { required property var modelData; width: (editorColumn.width - 16) / 2; key: modelData[0]; label: modelData[1]; value: page.color(modelData[0], ''); onPick: page.pickColor(key); onEdit: function(text) { page.editHex(key, text) } }
                        }
                    }
                }
                Column {
                    width: parent.width; spacing: 10
                    Rectangle { width: parent.width; height: 1; color: Style.line }
                    Item {
                        width: parent.width; height: 18
                        Text { text: 'todas as ' + Object.keys(page.palette || {}).length + ' cores'; color: Style.soft; font.family: Style.mono; font.pixelSize: 12 }
                        TextLink { anchors.right: parent.right; text: page.showAll ? 'ocultar' : 'mostrar'; color: Style.soft; lineColor: 'transparent'; onClicked: page.showAll = !page.showAll }
                    }
                    Grid {
                        visible: page.showAll
                        columns: 2; columnSpacing: 16; rowSpacing: 10; width: parent.width
                        Repeater {
                            model: page.showAll ? Object.keys(page.palette || {}) : []
                            delegate: ColorRow { required property string modelData; width: (editorColumn.width - 16) / 2; key: modelData; label: modelData; value: page.color(modelData, ''); onPick: page.pickColor(key); onEdit: function(text) { page.editHex(key, text) } }
                        }
                    }
                    Rectangle { width: parent.width; height: 1; color: Style.line }
                }
                Item {
                    visible: !!(page.session && page.session.dirty)
                    width: parent.width; height: 16
                    Text { text: '● alterações não salvas'; color: Style.pink; font.family: Style.mono; font.pixelSize: 11 }
                    TextLink { anchors.right: parent.right; text: 'reverter'; font.pixelSize: 11; onClicked: page.session.revert() }
                }
                Row {
                    width: parent.width; spacing: 12
                    PixelButton {
                        width: parent.width - saveButton.width - 12
                        text: 'APLICAR'
                        enabled: page.app.canApply() && (page.session.dirty || (page.current !== '' && page.current !== '__new'))
                        onClicked: page.apply()
                    }
                    PixelButton { id: saveButton; text: 'Salvar como…'; primary: false; onClicked: saveDialog.open() }
                }
            }
        }
    }
}
