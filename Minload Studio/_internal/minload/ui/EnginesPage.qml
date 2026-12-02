import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// Service-status board for the three engines, plus first-run setup.
Item {
    id: page
    property var shell
    readonly property int lane: 900
    property bool guided: false
    readonly property bool guiding: backend.firstRun || guided
    readonly property string title: guiding ? "Set up Minload" : "Engines"
    readonly property string subtitle: guiding ? "Pick where each engine comes from. Nothing changes until you confirm." : "yt-dlp, FFmpeg and Deno: where they live, which copy runs, and updates."
    function leaveGuide() {
        if (backend.firstRun) backend.finishOnboarding()
        guided = false
        shell.goTo(backend.readyDownload || !backend.readyConvert ? 0 : 1)
    }
    property var picked: ({})
    readonly property var rows: backend.engineRows
    // the board gives up width gracefully when the Activity panel is open
    readonly property bool roomy: column.width >= 880
    readonly property int statusWidth: roomy ? 150 : 112
    readonly property int copyWidth: roomy ? 300 : 226
    readonly property bool anyReady: backend.readyDownload || backend.readyConvert
    readonly property var foundIdle: rows.filter(function(r) { return r.system && r.using !== "system" && !r.portable })

    // by default only what needs work is selected: missing portable copies and engines with an update
    function needsWork(r) { return r.preference !== "system" && (!r.portable || !!r.legacy || (!!r.update && r.update.state === "available")) }
    function isPicked(r) { return picked[r.id] !== undefined ? picked[r.id] : needsWork(r) }
    function setPicked(id, v) { var p = Object.assign({}, picked); p[id] = v; picked = p }
    function selectedNames() {
        var out = []
        for (var i = 0; i < rows.length; i++) if (isPicked(rows[i])) out = out.concat(rows[i].id === "ffmpeg" ? ["ffmpeg", "ffprobe"] : [rows[i].id])
        return out
    }
    readonly property int pickedCount: rows.filter(function(r) { return isPicked(r) }).length
    readonly property bool pickedMissing: rows.some(function(r) { return isPicked(r) && !r.portable })
    function useFound() { for (var i = 0; i < foundIdle.length; i++) backend.setEngineSource(foundIdle[i].id, "system") }
    function bundleName(id) { return id === "ffmpeg" ? "FFmpeg" : id === "deno" ? "Deno" : id === "yt-dlp" ? "yt-dlp" : id }

    Flickable {
        id: flick
        anchors.fill: parent
        clip: true
        contentHeight: column.implicitHeight + 56
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Scroller {}

        ColumnLayout {
            id: column
            width: Math.min(900, flick.width - 56); x: (flick.width - width) / 2; y: 24
            spacing: 14

            SetupFlow {
                Layout.fillWidth: true
                objectName: "setupFlow"
                visible: page.guiding
                shell: page.shell
                firstRun: backend.firstRun
                onFinished: page.leaveGuide()
                onCancelled: { if (backend.firstRun) page.leaveGuide(); else page.guided = false }
            }

            Callout {
                Layout.fillWidth: true
                visible: !page.guiding && page.foundIdle.length > 0
                tone: "petrol"; iconName: "computer"
                heading: "Found on this computer"
                text: page.foundIdle.map(function(r) { return r.name + (r.systemVersion ? " " + r.systemVersion : "") }).join("  ·  ") + ". Minload can run these as they are: nothing is downloaded, and they are never changed."
                Btn { text: "Use these copies"; compact: true; enabled: backend.canChangeTools; onClicked: { page.useFound(); page.picked = ({}) } }
            }

            // where engines live
            StationPanel {
                Layout.fillWidth: true
                visible: !page.guiding
                title: "Location"; stop: "passed"; open: true
                summary: backend.toolPathIsDefault ? "Portable: inside Minload's own data folder." : "Custom folder."
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    PathField { path: backend.toolPath; iconName: backend.toolPathIsDefault ? "portable" : "folder"; Layout.fillWidth: true; Accessible.description: "Engine folder" }
                    Btn { text: "Change…"; enabled: backend.canChangeTools; onClicked: page.shell.chooseToolFolder() }
                    Btn { text: "Use the default"; kind: "ghost"; visible: !backend.toolPathIsDefault; enabled: backend.canChangeTools; onClicked: backend.resetToolFolder() }
                    Btn { iconName: "reveal"; tip: "Open this folder"; onClicked: backend.openTools() }
                }
                Txt { Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall; text: "Install and Update write only to this folder. Copies elsewhere on this computer are used only when you pick them, and are never modified." }
            }

            // the status board
            Panel {
                Layout.fillWidth: true
                visible: !page.guiding
                padding: 0
                implicitHeight: boardCol.implicitHeight
                ColumnLayout {
                    id: boardCol
                    width: parent.width; spacing: 0
                    Item {
                        Layout.fillWidth: true; Layout.preferredHeight: 58
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 16; spacing: 12
                            Text { text: "Engines"; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold }
                            Text {
                                Layout.fillWidth: true
                                text: backend.checkingUpdates ? "Checking upstream releases…" : page.rows.filter(function(r) { return r.ready }).length + " of 3 available"
                                color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tSmall
                            }
                            Btn { text: backend.checkingUpdates ? "Checking…" : "Check for updates"; compact: true; iconName: "update"; busy: backend.checkingUpdates; enabled: !backend.checkingUpdates && !backend.installing; onClicked: backend.checkUpdates() }
                            Btn { compact: true; iconName: "retry"; tip: "Look for engines again"; kind: "ghost"; enabled: backend.canChangeTools; onClicked: backend.refresh() }
                            Btn { text: "Guided setup"; compact: true; kind: "ghost"; iconName: "arrowRight"; trailingIcon: true; enabled: backend.canChangeTools; onClicked: { page.guided = true; flick.contentY = 0 } }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
                    Item {
                        Layout.fillWidth: true; Layout.preferredHeight: 34
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 20; spacing: 16
                            Caps { text: "Engine"; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.leftMargin: 36 }
                            Caps { text: "Status"; Layout.preferredWidth: page.statusWidth }
                            Caps { text: "Copy in use"; Layout.preferredWidth: page.copyWidth }
                        }
                    }
                    Repeater {
                        model: page.rows
                        delegate: ColumnLayout {
                            id: er
                            required property var modelData
                            required property int index
                            readonly property var up: modelData.update || ({})
                            readonly property string word: !modelData.ready ? (modelData.id === "deno" ? "Optional" : "Missing")
                                : modelData.legacy ? "Faster build" : up.state === "available" ? "Update available" : up.state === "current" ? "Up to date" : "Ready"
                            readonly property color wordColor: !modelData.ready ? (modelData.id === "deno" ? Theme.ink3 : Theme.amber)
                                : modelData.legacy || up.state === "available" ? Theme.amber : Theme.petrolHi
                            Layout.fillWidth: true; spacing: 0
                            Rectangle { Layout.fillWidth: true; Layout.leftMargin: 20; Layout.rightMargin: 20; Layout.preferredHeight: 1; color: Theme.line; opacity: .7 }
                            RowLayout {
                                Layout.fillWidth: true; Layout.leftMargin: 20; Layout.rightMargin: 20; Layout.topMargin: 14; Layout.bottomMargin: 14
                                spacing: 16
                                Check { Layout.alignment: Qt.AlignTop; checked: page.isPicked(er.modelData); enabled: backend.canChangeTools; onToggled: page.setPicked(er.modelData.id, checked); Accessible.name: "Select " + er.modelData.name + " for install or update" }
                                ColumnLayout {
                                    Layout.fillWidth: true; Layout.preferredWidth: 1; spacing: 3
                                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: er.modelData.name; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold }
                                    Text { Layout.fillWidth: true; text: er.modelData.legacy ? "This copy unpacks itself on every run (about 5 s). Update to the folder build, which starts in about 1 s." : er.modelData.role + (er.modelData.ready || er.modelData.id === "deno" ? "" : " · needed for " + er.modelData.needed); wrapMode: Text.WordWrap; color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tSmall; elide: Text.ElideRight }
                                    Text {
                                        Layout.fillWidth: true
                                        text: er.modelData.path ? er.modelData.path : er.modelData.preference === "system" ? "Not found on this computer" : "Not in the engine folder yet. Tick it and press Install selected."
                                        color: Theme.ink3; font.family: er.modelData.path ? Theme.mono : Theme.sans; font.pixelSize: 11; elide: Text.ElideMiddle
                                    }
                                }
                                ColumnLayout {
                                    Layout.preferredWidth: page.statusWidth; Layout.maximumWidth: page.statusWidth; Layout.fillWidth: false; spacing: 4; Layout.alignment: Qt.AlignTop
                                    RowLayout {
                                        spacing: 7
                                        Rectangle { Layout.preferredWidth: 8; Layout.preferredHeight: 8; radius: 4; color: er.modelData.ready && er.up.state !== "available" ? Theme.petrol : "transparent"; border.width: 1.5; border.color: er.wordColor }
                                        Text { text: er.word; color: er.wordColor; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.weight: Font.Bold }
                                    }
                                    Skeleton { visible: er.modelData.ready && !er.modelData.version; Layout.preferredWidth: 72; Layout.preferredHeight: 12; radius: 3 }
                                    Text {
                                        visible: !!er.modelData.version || !er.modelData.ready
                                        Layout.fillWidth: true
                                        text: !er.modelData.ready ? "—" : er.modelData.version + (er.up.state === "available" && er.up.latest ? "  →  " + er.up.latest : "")
                                        color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 }; elide: Text.ElideRight
                                    }
                                }
                                Segmented {
                                    Layout.preferredWidth: page.copyWidth; Layout.alignment: Qt.AlignTop
                                    enabled: backend.canChangeTools
                                    options: page.roomy ? [{ label: "Minload's folder", icon: "portable" }, { label: "This computer", icon: "computer" }] : [{ label: "Minload", icon: "portable" }, { label: "This PC", icon: "computer" }]
                                    disabled: er.modelData.system ? [] : [1]
                                    current: er.modelData.preference === "system" ? 1 : 0
                                    onPicked: function(i) { backend.setEngineSource(er.modelData.id, i === 1 ? "system" : "portable") }
                                    ToolTip.visible: hoverSeg.hovered && !er.modelData.system
                                    ToolTip.text: "No copy of " + er.modelData.name + " was found on PATH."
                                    ToolTip.delay: 500
                                    HoverHandler { id: hoverSeg }
                                }
                            }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
                    // install / update bar
                    ColumnLayout {
                        Layout.fillWidth: true; Layout.margins: 20; spacing: 12
                        RowLayout {
                            Layout.fillWidth: true; spacing: 10
                            Icon { name: "shield"; size: 18; color: Theme.ink3 }
                            Txt { Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall; text: "Official GitHub releases only. Each file is checked against its published SHA-256 and version-tested before it replaces anything; a failed update rolls back." }
                            Btn { text: "Update selected"; iconName: "update"; busy: backend.installing; kind: page.pickedMissing ? "secondary" : "primary"; enabled: backend.canChangeTools && page.pickedCount > 0; onClicked: backend.installSelected(page.selectedNames(), true) }
                            Btn { visible: page.pickedMissing; text: backend.installing ? "Installing…" : "Install selected"; kind: "primary"; iconName: "download"; busy: backend.installing; enabled: backend.canChangeTools && page.pickedCount > 0; onClicked: backend.installSelected(page.selectedNames(), false) }
                        }
                        SetupProgress {
                            Layout.fillWidth: true; Layout.topMargin: 4
                            visible: Object.keys(backend.setupSteps).length > 0
                        }
                    }
                }
            }
            Txt { visible: !page.guiding; Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tMeta; text: "Deno is optional and only helps with sites that need a JavaScript runtime, such as some YouTube formats. On macOS, FFmpeg is not installed automatically: use a copy on this computer." }
        }
    }
}
