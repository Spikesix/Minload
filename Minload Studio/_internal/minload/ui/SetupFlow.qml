import QtQuick
import QtQuick.Layouts
import "."

// Guided setup: for each engine, say what it is for and let the user pick where it comes from,
// then show exactly what will happen before anything is downloaded or changed.
ColumnLayout {
    id: f
    property var shell
    property bool firstRun: true
    signal finished()
    signal cancelled()

    readonly property var rows: backend.engineRows
    property var picks: ({})
    property string phase: "choose"            // choose | work | result
    spacing: 14

    function rowOf(id) { for (var i = 0; i < rows.length; i++) if (rows[i].id === id) return rows[i]; return null }
    function defaultChoice(r) {
        if (r.preference === "system" && r.system) return "system"
        if (r.portable && !r.legacy) return "portable"
        if (r.system) return "system"
        return "download"
    }
    function choiceOf(r) { var c = picks[r.id]; return c !== undefined && available(r).indexOf(c) >= 0 ? c : defaultChoice(r) }
    function available(r) {
        var a = []
        if (r.system) a.push("system")
        if (r.portable) a.push("portable")
        if (!r.portable || r.legacy) a.push("download")
        a.push("skip")
        return a
    }
    function pick(id, c) { var p = Object.assign({}, picks); p[id] = c; picks = p }
    readonly property var plan: {
        var out = {}
        for (var i = 0; i < rows.length; i++) out[rows[i].id] = choiceOf(rows[i])
        return out
    }
    readonly property var downloads: rows.filter(function(r) { return plan[r.id] === "download" })
    readonly property var missingRequired: rows.filter(function(r) { return r.id !== "deno" && plan[r.id] === "skip" })
    function target(r) {
        var sep = backend.toolPath.indexOf("/") >= 0 && backend.toolPath.indexOf("\\") < 0 ? "/" : "\\"
        var base = backend.toolPath.replace(/[\\\/]+$/, "")
        return r.id === "yt-dlp" ? base + sep + "yt-dlp" + sep : r.id === "ffmpeg" ? base + sep + "ffmpeg.exe, ffprobe.exe" : base + sep + "deno.exe"
    }
    function short(r) { return r.id === "ffmpeg" ? "FFmpeg" : r.name }
    function start() {
        var wanted = downloads.length > 0
        backend.applySetup(plan)
        // if the backend refused (busy, or settings could not be saved), stay on the choices instead of a stuck progress view
        phase = wanted ? (backend.installing ? "work" : "choose") : "result"
    }
    function restart() { phase = "choose" }

    readonly property bool busy: backend.installing
    onBusyChanged: if (!busy && phase === "work") phase = "result"
    readonly property var stepStates: {
        var s = backend.setupSteps, out = []
        for (var k in s) out.push(s[k].state)
        return out
    }
    readonly property int failedCount: stepStates.filter(function(x) { return x === "failed" }).length

    // ---------------------------------------------------------------- intro and route
    Panel {
        Layout.fillWidth: true
        borderColor: Theme.petrolLine
        padding: 22
        ColumnLayout {
            width: parent.width; spacing: 16
            RowLayout {
                Layout.fillWidth: true; spacing: 16
                Image { visible: f.firstRun; source: "../assets/logo.png"; fillMode: Image.PreserveAspectFit; sourceSize.width: 96; Layout.preferredWidth: 44; Layout.preferredHeight: 34; Layout.alignment: Qt.AlignTop; Accessible.name: "Minload logo" }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 6
                    Text {
                        text: f.phase === "work" ? "Getting your engines" : f.phase === "result" ? (f.failedCount ? "Almost there" : backend.readyDownload ? "Minload is ready" : backend.readyConvert ? "Ready to convert" : "Saved, but not ready yet") : f.firstRun ? "Minload needs three free programs" : "Choose your engines again"
                        color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tLarge; font.weight: Font.DemiBold
                    }
                    Txt {
                        Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall
                        text: f.phase === "work" ? "Each engine comes from its official GitHub release, is checked against its published SHA-256 fingerprint, and is test-run before Minload uses it. You can switch pages while this runs."
                            : f.phase === "result" ? (f.failedCount ? "Some engines could not be installed. The reason is shown below, with a way to fix it."
                                : backend.readyDownload ? "Here is what Minload will use. You can change any of it later from Engines."
                                : backend.readyConvert ? "Convert works now. Download also needs yt-dlp, which you can add from Engines at any time."
                                : "Your choices are saved. Download and Convert start working once FFmpeg is set up" + (backend.engines["yt-dlp"] ? "." : ", and Download also needs yt-dlp."))
                            : "They do the actual downloading and converting. For each one, pick where Minload gets it. If you already have it on this computer, Minload can use that copy as it is. Nothing is downloaded or changed until you press the button at the bottom."
                    }
                }
            }
            RouteStrip {
                Layout.fillWidth: true
                labels: ["Choose", "Get engines", "Ready"]
                states: f.phase === "choose" ? ["current", "ahead", "ahead"]
                      : f.phase === "work" ? ["passed", "working", "ahead"]
                      : [ "passed", f.failedCount ? "failed" : "passed", f.failedCount ? "ahead" : backend.readyDownload ? "current" : "warn"]
                details: [f.phase === "choose" ? "Where each engine comes from" : "Done",
                          f.phase === "choose" ? (f.downloads.length ? f.downloads.length + (f.downloads.length === 1 ? " download" : " downloads") : "Nothing to download")
                              : f.phase === "work" ? "Downloading and checking" : f.failedCount ? f.failedCount + " not installed" : "Verified",
                          f.phase === "result" && !f.failedCount ? (backend.readyDownload ? "Download and Convert" : backend.readyConvert ? "Convert only" : "FFmpeg still needed") : ""]
            }
        }
    }

    // ---------------------------------------------------------------- one card per engine
    Repeater {
        model: f.phase === "choose" ? f.rows : []
        delegate: Panel {
            id: card
            required property var modelData
            readonly property var r: modelData
            readonly property string choice: f.choiceOf(r)
            readonly property bool wide: f.width > 760
            Layout.fillWidth: true
            padding: 20
            lifted: false
            GridLayout {
                width: parent.width
                columns: card.wide ? 2 : 1
                columnSpacing: 24; rowSpacing: 14
                ColumnLayout {
                    Layout.preferredWidth: card.wide ? 230 : -1
                    Layout.maximumWidth: card.wide ? 230 : 100000
                    Layout.fillWidth: !card.wide
                    Layout.alignment: Qt.AlignTop
                    spacing: 8
                    Text { text: card.r.name; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold }
                    Tag {
                        text: card.r.id === "deno" ? "Optional" : "Needed for " + card.r.needed
                        tone: card.r.id === "deno" ? "neutral" : "amber"
                    }
                    Txt { Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall; text: card.r.plain }
                }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 8
                    ChoiceOption {
                        Layout.fillWidth: true
                        visible: card.r.system
                        iconName: "computer"
                        heading: "Use the copy on this computer"
                        badge: f.defaultChoice(card.r) === "system" ? "Found" : ""
                        path: card.r.systemPath + (card.r.systemVersion ? "   ·   " + card.r.systemVersion : "")
                        detail: "Nothing is downloaded. Minload runs it from where it is and never changes, moves or updates it."
                        selected: card.choice === "system"
                        onClicked: f.pick(card.r.id, "system")
                    }
                    ChoiceOption {
                        Layout.fillWidth: true
                        visible: card.r.portable
                        iconName: "portable"
                        heading: card.r.legacy ? "Keep the copy in Minload's folder (older, slower build)" : "Keep the copy in Minload's folder"
                        badge: !card.r.system && !card.r.legacy ? "Installed" : ""
                        path: card.r.portablePath + (card.r.portableVersion ? "   ·   " + card.r.portableVersion : "")
                        detail: "Already downloaded earlier. Nothing new is downloaded."
                        selected: card.choice === "portable"
                        onClicked: f.pick(card.r.id, "portable")
                    }
                    ChoiceOption {
                        Layout.fillWidth: true
                        visible: !card.r.portable || card.r.legacy
                        iconName: "download"
                        heading: card.r.legacy ? "Download the faster build" : card.r.system ? "Download a separate copy for Minload" : "Download it for Minload"
                        path: f.target(card.r)
                        detail: "From the official GitHub release, " + card.r.disk + " on disk. Stays inside Minload's engine folder, and you can update it from Engines."
                        selected: card.choice === "download"
                        onClicked: f.pick(card.r.id, "download")
                    }
                    ChoiceOption {
                        Layout.fillWidth: true
                        iconName: "minus"; quiet: true
                        heading: "Not now"
                        detail: card.r.without
                        selected: card.choice === "skip"
                        onClicked: f.pick(card.r.id, "skip")
                    }
                }
            }
        }
    }

    // ---------------------------------------------------------------- where downloads go
    Panel {
        Layout.fillWidth: true
        visible: f.phase === "choose" && f.downloads.length > 0
        lifted: false
        padding: 20
        ColumnLayout {
            width: parent.width; spacing: 10
            Text { text: "Where downloaded engines go"; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold }
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                PathField { path: backend.toolPath; iconName: backend.toolPathIsDefault ? "portable" : "folder"; Layout.fillWidth: true; Accessible.description: "Engine folder" }
                Btn { text: "Change…"; enabled: backend.canChangeTools; onClicked: f.shell.chooseToolFolder() }
                Btn { text: "Use the default"; kind: "ghost"; visible: !backend.toolPathIsDefault; enabled: backend.canChangeTools; onClicked: backend.resetToolFolder() }
            }
            Txt {
                Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall
                text: backend.toolPathIsDefault
                    ? "The default is inside Minload's own data folder, next to the program. Moving or deleting the Minload folder takes the engines with it, and nothing is installed into Windows."
                    : "A folder you picked. Minload writes only the engine files here and changes nothing else in it."
            }
        }
    }

    // ---------------------------------------------------------------- what happens next
    Panel {
        Layout.fillWidth: true
        visible: f.phase === "choose"
        borderColor: Theme.petrolLine
        padding: 20
        ColumnLayout {
            width: parent.width; spacing: 12
            Text { text: "When you continue"; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold }
            Repeater {
                model: f.rows
                delegate: RowLayout {
                    required property var modelData
                    readonly property string c: f.plan[modelData.id]
                    Layout.fillWidth: true; spacing: 10
                    Icon { Layout.alignment: Qt.AlignTop; name: c === "download" ? "download" : c === "system" ? "computer" : c === "portable" ? "portable" : "minus"; size: 16; color: c === "skip" ? Theme.ink3 : Theme.petrolHi }
                    Text {
                        Layout.fillWidth: true; wrapMode: Text.WordWrap
                        textFormat: Text.StyledText
                        text: (c === "download" ? "Download <b>" + f.short(modelData) + "</b> into the engine folder"
                            : c === "system" ? "Use <b>" + f.short(modelData) + "</b> from this computer, nothing downloaded"
                            : c === "portable" ? "Keep <b>" + f.short(modelData) + "</b> from Minload's folder"
                            : "Skip <b>" + f.short(modelData) + "</b> for now")
                        color: c === "skip" ? Theme.ink3 : Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tSmall
                    }
                }
            }
            Callout {
                Layout.fillWidth: true
                visible: f.missingRequired.length > 0
                tone: "amber"; iconName: "alert"
                text: f.missingRequired.map(function(r) { return f.short(r) }).join(" and ") + (f.missingRequired.length > 1 ? " are" : " is")
                    + " skipped: " + (f.missingRequired.some(function(r) { return r.id === "ffmpeg" }) ? "Download and Convert will not work" : "Download will not work") + " until you set it up from Engines."
            }
            RowLayout {
                Layout.fillWidth: true; Layout.topMargin: 4; spacing: 10
                Txt { Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tMeta; text: f.downloads.length ? "Needs an internet connection. Usually under a minute; FFmpeg is the largest." : "Takes a moment. Nothing leaves this computer." }
                Btn { text: f.firstRun ? "Skip setup" : "Cancel"; kind: "ghost"; onClicked: f.cancelled() }
                Btn {
                    kind: "primary"; iconName: f.downloads.length ? "download" : "arrowRight"; trailingIcon: !f.downloads.length
                    text: f.downloads.length ? "Download " + (f.downloads.length === 1 ? "1 engine" : f.downloads.length + " engines") + " and continue" : "Continue"
                    enabled: backend.canChangeTools
                    onClicked: f.start()
                }
            }
        }
    }

    // ---------------------------------------------------------------- downloading and checking
    Panel {
        Layout.fillWidth: true
        visible: f.phase === "work" || (f.phase === "result" && f.failedCount > 0)
        lifted: f.phase === "work"
        borderColor: f.phase === "work" ? Theme.petrolLine : Theme.line
        padding: 20
        SetupProgress { width: parent.width }
    }

    // ---------------------------------------------------------------- the result
    Panel {
        Layout.fillWidth: true
        visible: f.phase === "result"
        padding: 20
        borderColor: f.failedCount ? Theme.line : Theme.petrolLine
        ColumnLayout {
            width: parent.width; spacing: 12
            Text { text: "In use now"; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold }
            Repeater {
                model: f.rows
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true; spacing: 12
                    Rectangle { Layout.alignment: Qt.AlignTop; Layout.topMargin: 5; Layout.preferredWidth: 8; Layout.preferredHeight: 8; radius: 4; color: modelData.ready ? Theme.petrol : "transparent"; border.width: modelData.ready ? 0 : 1.5; border.color: modelData.id === "deno" ? Theme.ink3 : Theme.amber }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        RowLayout {
                            spacing: 10
                            Text { text: modelData.name; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold }
                            Text {
                                text: !modelData.ready ? (modelData.id === "deno" ? "Not set up · optional" : "Not set up") : (modelData.using === "system" ? "From this computer" : backend.setupSteps[modelData.id] && backend.setupSteps[modelData.id].state === "done" ? "Downloaded just now into Minload's folder" : "From Minload's folder") + (modelData.version ? "  ·  " + modelData.version : "")
                                color: modelData.ready ? Theme.ink2 : modelData.id === "deno" ? Theme.ink3 : Theme.amber; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.features: { "tnum": 1 }
                            }
                        }
                        Text { visible: !!modelData.path; Layout.fillWidth: true; text: modelData.path; elide: Text.ElideMiddle; color: Theme.ink3; font.family: Theme.mono; font.pixelSize: 12 }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true; Layout.topMargin: 6; spacing: 10
                Txt {
                    Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tMeta
                    text: backend.readyDownload ? "Paste a link on the Download page to start." : "Missing pieces can be added later from Engines, or with Change choices."
                }
                Btn { text: "Change choices"; kind: backend.readyDownload || f.failedCount ? "ghost" : "secondary"; onClicked: f.restart() }
                Btn { visible: f.failedCount > 0; text: "Try again"; kind: "primary"; iconName: "retry"; enabled: backend.canChangeTools; onClicked: f.start() }
                Btn {
                    kind: f.failedCount ? "secondary" : "primary"; iconName: "arrowRight"; trailingIcon: true
                    text: backend.readyDownload ? "Start downloading" : backend.readyConvert ? "Go to Convert" : "Continue anyway"
                    onClicked: f.finished()
                }
            }
        }
    }
}
