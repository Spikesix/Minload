import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Window
import QtQuick.Effects
import "."

ApplicationWindow {
    id: win
    objectName: "minloadWindow"
    width: Math.max(1000, Math.min(1440, Screen.desktopAvailableWidth - 80))
    height: Math.max(660, Math.min(880, Screen.desktopAvailableHeight - 60))
    minimumWidth: 1000; minimumHeight: 660
    visible: true
    title: "Minload Studio"
    color: Theme.ground
    font.family: Theme.sans
    font.pixelSize: Theme.tBody
    palette.window: Theme.ground; palette.windowText: Theme.ink; palette.base: Theme.inset; palette.text: Theme.ink
    palette.button: Theme.raised; palette.buttonText: Theme.ink; palette.highlight: Theme.petrolDeep; palette.highlightedText: Theme.ink
    palette.toolTipBase: "#1f3038"; palette.toolTipText: Theme.ink; palette.placeholderText: Theme.ink3
    palette.mid: Theme.line; palette.dark: Theme.lineStrong; palette.light: Theme.raised; palette.shadow: "#000000"

    property int page: 0
    readonly property bool wide: width >= 1260
    property bool activityPinned: false
    property bool drawerOpen: false
    readonly property bool activityColumn: wide && activityPinned
    property string logId: ""
    // Only the visible page is built before the first frame; the rest are prepared in the background right after.
    property bool warmed: false
    readonly property var slots: [slot0, slot1, slot2, slot3, slot4]
    readonly property var current: slots[page].item
    readonly property var fallbackTitles: ["Download", "Convert", "History", "Engines", "Settings"]
    function pageItem(i) { var s = slots[i]; s.forced = true; s.asynchronous = false; return s.item }
    property var downloadPage: slot0.item
    property var convertPage: slot1.item
    Timer { interval: 350; running: true; onTriggered: win.warmed = true }
    readonly property var nav: [
        { label: "Download", icon: "download" }, { label: "Convert", icon: "convert" }, { label: "History", icon: "history" },
        { label: "Engines", icon: "engines" }, { label: "Settings", icon: "settings" } ]

    function goTo(p) { if (p >= 0 && p < slots.length && p !== page) page = p }
    function revealActivity() { if (wide) activityPinned = true; else drawerOpen = true }
    function toggleActivity() { if (wide) activityPinned = !activityPinned; else drawerOpen = !drawerOpen }
    function chooseOutputFolder() { folderDialog.open() }
    function chooseToolFolder() { toolsDialog.open() }
    function chooseFiles() { fileDialog.open() }
    function choosePlaylists() { playlistDialog.open() }
    function choosePlaylistFolder() { playlistFolderDialog.open() }
    function confirmClearHistory() { clearSheet.open() }
    function showLogs(id) { logId = id; logSheet.open() }
    function runAgain(r) {
        if (r.kind === "Convert") { goTo(1); pageItem(1).choose(["file:///" + String(r.source).replace(/\\/g, "/")]) }
        else { goTo(0); pageItem(0).load(r.source, String(r.profile).match(/^(MP3|M4A|WAV|FLAC|OPUS)/) !== null) }
    }

    Component.onCompleted: {
        if (backend.firstRun && !backend.readyDownload) page = 3
        else if (backend.firstRun) backend.finishOnboarding()
    }
    onClosing: function(event) { if (backend.active || backend.installing) { event.accepted = false; closeSheet.open() } }
    Connections {
        target: backend
        function onNoticeChanged() { if (backend.noticeTone !== "progress") toast.show(backend.notice, backend.noticeTone) }
    }

    FolderDialog { id: folderDialog; title: "Choose where to save media"; currentFolder: "file:///" + String(backend.folder).replace(/\\/g, "/"); onAccepted: backend.setFolder(selectedFolder) }
    FolderDialog { id: toolsDialog; title: "Choose the engine folder"; onAccepted: backend.setToolFolder(selectedFolder) }
    FileDialog {
        id: fileDialog; title: "Choose media files to convert"; fileMode: FileDialog.OpenFiles
        nameFilters: ["Media (*.mp4 *.mkv *.webm *.mov *.avi *.mp3 *.m4a *.wav *.flac *.opus *.ogg *.aac *.wmv *.m4v *.ts *.flv)", "All files (*)"]
        onAccepted: { win.goTo(1); win.pageItem(1).choose(selectedFiles) }
    }
    FolderDialog {
        id: playlistFolderDialog
        title: "Choose a Google Takeout playlist folder"
        onAccepted: { win.goTo(0); win.pageItem(0).loadLists([String(selectedFolder)]) }
    }
    FileDialog {
        id: playlistDialog; title: "Choose a NewPipe backup or playlist exports"; fileMode: FileDialog.OpenFiles
        nameFilters: ["Playlists (*.zip *.db *.csv *.m3u *.m3u8)", "All files (*)"]
        onAccepted: { win.goTo(0); win.pageItem(0).loadLists(selectedFiles.map(String)) }
    }
    Sheet { id: closeSheet; title: "Work is still on the line"; message: "Cancel or finish the queued jobs, and let engine setup complete, before closing Minload."; cancelText: "Keep working" }
    Sheet { id: clearSheet; title: "Clear all history?"; message: "This removes the list of arrivals. Saved media files stay where they are."; confirmText: "Clear history"; danger: true; onConfirmed: backend.clearHistory() }
    Sheet {
        id: logSheet; title: "Engine log"; cancelText: "Close"
        width: Math.min(win.width - 120, 820)
        onOpened: logText.text = backend.logs(win.logId) || "No engine output yet."
        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: Math.min(win.height - 300, 380)
            radius: Theme.radius; color: Theme.inset; border.color: Theme.line
            ScrollView {
                anchors.fill: parent; anchors.margins: 2
                TextArea {
                    id: logText; readOnly: true; selectByMouse: true; wrapMode: TextEdit.WrapAnywhere
                    color: Theme.ink2; selectionColor: Theme.petrolDeep; selectedTextColor: Theme.ink
                    font.family: Theme.mono; font.pixelSize: 12; padding: 12; background: null
                    Timer { interval: 700; repeat: true; running: logSheet.visible; onTriggered: logText.text = backend.logs(win.logId) || "No engine output yet." }
                }
            }
        }
        Btn { text: "Copy log"; iconName: "copy"; compact: true; onClicked: backend.copyText(logText.text) }
    }

    Shortcut { sequence: "Ctrl+1"; onActivated: win.goTo(0) }
    Shortcut { sequence: "Ctrl+2"; onActivated: win.goTo(1) }
    Shortcut { sequence: "Ctrl+3"; onActivated: win.goTo(2) }
    Shortcut { sequence: "Ctrl+4"; onActivated: win.goTo(3) }
    Shortcut { sequence: "Ctrl+5"; onActivated: win.goTo(4) }
    Shortcut { sequence: "Ctrl+J"; onActivated: win.toggleActivity() }
    Shortcut { sequence: "Ctrl+O"; onActivated: win.chooseFiles() }
    Shortcut { sequence: "Ctrl+L"; onActivated: { win.goTo(0); win.pageItem(0).focusLinks() } }
    Shortcut { sequence: "Esc"; enabled: win.drawerOpen; onActivated: win.drawerOpen = false }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ---------------- rail
        Rectangle {
            Layout.fillHeight: true; Layout.preferredWidth: 228
            gradient: Gradient { GradientStop { position: 0; color: "#111416" } GradientStop { position: 1; color: Theme.rail } }
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.line }
            ColumnLayout {
                anchors.fill: parent; anchors.margins: 14; anchors.rightMargin: 15
                spacing: 4
                RowLayout {
                    Layout.fillWidth: true; Layout.preferredHeight: 52; Layout.leftMargin: 6; Layout.bottomMargin: 14
                    spacing: 10
                    Image { source: "../assets/logo.png"; fillMode: Image.PreserveAspectFit; sourceSize.width: 96; Layout.preferredWidth: 36; Layout.preferredHeight: 28; Accessible.name: "Minload logo" }
                    Column {
                        spacing: 0
                        Text { text: "Minload"; color: Theme.ink; font.family: Theme.sans; font.pixelSize: 18; font.weight: Font.Bold }
                        Text { text: "Studio " + backend.appVersion; color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta }
                    }
                }
                Repeater {
                    model: win.nav
                    delegate: AbstractButton {
                        id: navItem
                        required property var modelData
                        required property int index
                        readonly property bool active: win.page === index
                        readonly property bool needsSetup: index === 3 && !backend.readyDownload
                        Layout.fillWidth: true; Layout.preferredHeight: 42
                        hoverEnabled: true; focusPolicy: Qt.StrongFocus
                        Accessible.role: Accessible.PageTab; Accessible.name: modelData.label; Accessible.selected: active
                        onClicked: win.goTo(index)
                        ToolTip.visible: hovered; ToolTip.delay: 900; ToolTip.text: "Ctrl+" + (index + 1)
                        background: Rectangle {
                            radius: 8
                            color: navItem.active ? Theme.petrolWash : navItem.hovered ? Theme.panel : "transparent"
                            border.color: navItem.active ? Theme.petrolLine : "transparent"
                            Behavior on color { ColorAnimation { duration: Theme.fast } }
                            Rectangle { anchors.fill: parent; anchors.margins: -2; radius: 10; color: "transparent"; border.width: 2; border.color: Theme.petrol; visible: navItem.visualFocus }
                        }
                        contentItem: RowLayout {
                            spacing: 12
                            Item { Layout.preferredWidth: 2 }
                            Icon { name: navItem.modelData.icon; size: 18; color: navItem.active ? Theme.petrolHi : navItem.hovered ? Theme.ink : Theme.ink2 }
                            Text {
                                Layout.fillWidth: true
                                text: navItem.modelData.label
                                color: navItem.active || navItem.hovered ? Theme.ink : Theme.ink2
                                font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: navItem.active ? Font.DemiBold : Font.Medium
                                topPadding: 2
                            }
                            Rectangle {
                                visible: navItem.needsSetup || (navItem.index === 2 && false)
                                Layout.preferredWidth: 8; Layout.preferredHeight: 8; radius: 4; color: Theme.amber
                                Layout.rightMargin: 8
                            }
                        }
                    }
                }
                Item { Layout.fillHeight: true }
                // service status
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: statusCol.implicitHeight + 24
                    radius: 10; color: Theme.ground; border.color: Theme.line
                    ColumnLayout {
                        id: statusCol
                        x: 12; y: 12; width: parent.width - 24; spacing: 7
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            Text { Layout.fillWidth: true; text: backend.installing ? "Installing…" : backend.readyDownload ? "All lines running" : backend.readyConvert ? "Convert only" : "Setup needed"; color: backend.readyDownload ? Theme.ink : Theme.amber; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.weight: Font.DemiBold }
                        }
                        Repeater {
                            model: backend.engineRows
                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true; spacing: 8
                                Rectangle { Layout.preferredWidth: 8; Layout.preferredHeight: 8; radius: 4; color: modelData.ready ? Theme.petrol : "transparent"; border.width: modelData.ready ? 0 : 1.5; border.color: modelData.id === "deno" ? Theme.ink3 : Theme.amber }
                                Text { text: modelData.id === "ffmpeg" ? "FFmpeg" : modelData.name; color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tMeta }
                                Skeleton { visible: modelData.ready && !modelData.version; Layout.preferredWidth: 44; Layout.preferredHeight: 9; radius: 3; Layout.alignment: Qt.AlignRight }
                                Text { visible: !modelData.ready || !!modelData.version; Layout.fillWidth: true; horizontalAlignment: Text.AlignRight; text: modelData.ready ? modelData.version : modelData.id === "deno" ? "optional" : "not set up"; color: Theme.ink3; font.family: Theme.sans; font.pixelSize: 11; font.features: { "tnum": 1 }; elide: Text.ElideLeft }
                            }
                        }
                        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line; Layout.topMargin: 2 }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 6
                            Icon { name: "portable"; size: 13; color: Theme.ink3 }
                            Text { Layout.fillWidth: true; text: "Portable · data beside the app"; color: Theme.ink3; font.family: Theme.sans; font.pixelSize: 11; elide: Text.ElideRight }
                        }
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: win.goTo(3); Accessible.role: Accessible.Button; Accessible.name: "Open Engines" }
                }
            }
        }

        // ---------------- work area
        Item {
            id: work
            Layout.fillWidth: true; Layout.fillHeight: true
            // faint top-lit wash so the ground is not a flat field
            Rectangle {
                anchors.fill: parent
                gradient: Gradient { GradientStop { position: 0; color: Theme.groundTop } GradientStop { position: .35; color: Theme.ground } GradientStop { position: 1; color: Theme.ground } }
            }
            Item {
                id: topBar
                width: parent.width; height: 72
                RowLayout {
                    // the title shares the content lane's left edge, so the page has one spine
                    width: Math.min(win.current && win.current.lane ? win.current.lane : 900, parent.width - 56)
                    x: (parent.width - width) / 2; height: parent.height
                    spacing: 16
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        Text { text: win.current ? win.current.title : win.fallbackTitles[win.page]; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tPage; font.weight: Font.Bold; font.letterSpacing: -0.3 }
                        Text { Layout.fillWidth: true; text: win.current ? win.current.subtitle : ""; color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tSmall; elide: Text.ElideRight }
                    }
                    Btn {
                        id: activityToggle
                        visible: !win.activityColumn
                        text: backend.activeCount ? "Activity · " + backend.activeCount : "Activity"
                        iconName: "activity"
                        kind: backend.activeCount ? "secondary" : "ghost"
                        tip: "Ctrl+J"
                        onClicked: win.toggleActivity()
                    }
                }
            }
            Item {
                id: stage
                anchors.top: topBar.bottom; anchors.bottom: parent.bottom
                width: parent.width
                PageSlot { id: slot0; index: 0; currentPage: win.page; warm: win.warmed; sourceComponent: Component { DownloadPage { objectName: "downloadPage"; shell: win } } }
                PageSlot { id: slot1; index: 1; currentPage: win.page; warm: win.warmed; sourceComponent: Component { ConvertPage { objectName: "convertPage"; shell: win } } }
                PageSlot { id: slot2; index: 2; currentPage: win.page; warm: win.warmed; sourceComponent: Component { HistoryPage { shell: win } } }
                PageSlot { id: slot3; index: 3; currentPage: win.page; warm: win.warmed; sourceComponent: Component { EnginesPage { objectName: "enginesPage"; shell: win } } }
                PageSlot { id: slot4; index: 4; currentPage: win.page; warm: win.warmed; sourceComponent: Component { SettingsPage { shell: win } } }
            }
            // drag links or files anywhere onto the work area
            DropArea {
                anchors.fill: parent
                keys: ["text/uri-list", "text/plain"]
                enabled: win.page !== 1
                onDropped: function(e) {
                    var urls = e.urls || []
                    var local = urls.filter(function(u) { return String(u).indexOf("file:") === 0 })
                    if (local.length) {
                        var lists = local.filter(function(url) { return /\.(zip|db|csv|m3u8?)$/i.test(String(url)) || /\/$/.test(String(url)) })
                        var media = local.filter(function(url) { return lists.indexOf(url) < 0 })
                        if (media.length) { win.goTo(1); win.pageItem(1).choose(media) }
                        if (lists.length) { win.goTo(0); win.pageItem(0).loadLists(lists.map(String)) }
                        e.acceptProposedAction()
                        return
                    }
                    var text = e.hasText ? e.text : urls.map(function(u) { return String(u) }).join("\n")
                    if (text && /^https?:\/\//.test(text.trim())) { win.goTo(0); win.pageItem(0).load(text.trim(), false); e.acceptProposedAction() }
                }
            }
            Toast { id: toast; anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 22; z: 10 }
        }

        ActivityPanel {
            Layout.fillHeight: true; Layout.preferredWidth: 348
            visible: win.activityColumn
            onCloseRequested: win.activityPinned = false
            onShowLogs: function(id) { win.showLogs(id) }
        }
    }

    // narrow windows: activity slides over the work area
    Rectangle {
        anchors.fill: parent; color: "#99040a0c"
        opacity: win.drawerOpen && !win.wide ? 1 : 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.reduce ? 0 : 160 } }
        MouseArea { anchors.fill: parent; onClicked: win.drawerOpen = false }
    }
    Item {
        width: 360; height: parent.height
        x: win.drawerOpen && !win.wide ? parent.width - width : parent.width + 24
        visible: !win.wide
        Behavior on x { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
        RectangularShadow { anchors.fill: drawerPanel; offset.x: -10; blur: 36; spread: -6; color: "#cc000000"; visible: win.drawerOpen }
        Loader {
            id: drawerPanel; anchors.fill: parent; active: !win.wide && (win.drawerOpen || win.warmed); asynchronous: !win.drawerOpen
            sourceComponent: Component { ActivityPanel { drawer: true; onCloseRequested: win.drawerOpen = false; onShowLogs: function(id) { win.showLogs(id) } } }
        }
    }
}
