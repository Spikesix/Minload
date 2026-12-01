import QtQuick
import QtQuick.Layouts
import "."
import "time.js" as Time

// The optional stop between Inspect and Output. Closed and "No changes" by default, so skipping it costs nothing.
// Everything here applies to this job only; a new link resets it.
StationPanel {
    id: adj
    objectName: "adjust"
    property bool audio: false
    property string fmt: "mp4"
    property bool playlist: false
    property real seconds: 0
    property bool unlocked: false
    property bool expanded: false

    property string items: ""
    property bool subtitles: false
    property string subLangs: defaultLangs
    property bool autoSubs: false
    property string name: "profile"
    property int rate: 0
    property bool exact: false
    readonly property string defaultLangs: { var l = Qt.locale().name.split("_")[0]; return l.length === 2 && l !== "en" ? l + ",en" : "en" }

    readonly property bool clip: !playlist && part.active
    readonly property string cleanItems: items.replace(/\s+/g, "")
    readonly property string itemsError: playlist && cleanItems.length && !/^\d+(?:[-:]\d+)?(?:,\d+(?:[-:]\d+)?)*$/.test(cleanItems) ? "Write items as numbers and ranges, like 1-5, 8, 10." : ""
    readonly property string langsError: !audio && subtitles && !/^[A-Za-z0-9.*_-]+(?:[,\s]+[A-Za-z0-9.*_-]+)*$/.test(subLangs.trim()) ? "Write language codes separated by commas, like el, en." : ""
    readonly property string error: (!playlist ? part.error : "") || itemsError || langsError
    readonly property bool valid: !error.length
    readonly property bool subsAllowed: !audio && !clip

    readonly property var value: {
        var v = {}
        if (clip) { if (part.start) v.start = String(part.start); if (part.end !== null) v.end = String(part.end); if (exact && !audio) v.exact = true }
        if (playlist && cleanItems.length) v.items = cleanItems
        if (subsAllowed && subtitles) { v.subtitles = true; v.subLangs = subLangs.trim(); if (autoSubs) v.autoSubs = true }
        if (name !== "profile") v.name = name
        if (rate) v.rate = rate
        return v
    }
    readonly property var changes: {
        var c = []
        if (clip) c.push("Part " + Time.clock(part.start || 0) + "–" + (part.end !== null ? Time.clock(part.end) : "end") + (exact && !audio ? ", exact" : ""))
        if (playlist && cleanItems.length) c.push("Items " + cleanItems.replace(/,/g, ", "))
        if (subsAllowed && subtitles) c.push("Subtitles " + subLangs.trim().replace(/[,\s]+/g, ", "))
        if (name === "title") c.push("Name: title"); else if (name === "channel") c.push("Name: channel – title")
        if (rate) c.push("Up to " + rate + " MB/s")
        return c
    }
    readonly property string summaryText: !valid ? "Check the highlighted setting." : changes.length ? changes.join("  ·  ") : "No changes"
    readonly property string routeText: !valid ? "Check a setting" : !changes.length ? "No changes" : changes.length === 1 ? changes[0] : changes[0] + " +" + (changes.length - 1)

    function reset() {
        part.startText = ""; part.endText = ""; items = ""; subtitles = false; subLangs = defaultLangs; autoSubs = false
        name = "profile"; rate = 0; exact = false; expanded = false
    }

    title: "Adjust"
    stop: !unlocked ? "ahead" : !valid ? "failed" : "passed"
    open: unlocked && (expanded || !valid)
    hint: !unlocked ? "Optional. Opens with Output." : changes.length || !valid ? summaryText : "Optional: a part of the video, subtitles, file name, speed."
    summary: changes.length ? summaryText : "Change only what you need. Everything else stays as Output says."
    trailing: [
        Btn { text: "Reset"; compact: true; kind: "ghost"; visible: adj.unlocked && adj.changes.length > 0; onClicked: adj.reset() },
        Btn { text: adj.open ? "Done" : adj.changes.length ? "Edit" : "Open"; compact: true; enabled: adj.unlocked && adj.valid; iconName: adj.open ? "" : "plus"; onClicked: adj.expanded = !adj.expanded }
    ]

    GridLayout {
        Layout.fillWidth: true
        columns: 2; columnSpacing: 20; rowSpacing: 14

        FieldLabel { text: "Part"; visible: !adj.playlist }
        ColumnLayout {
            visible: !adj.playlist; Layout.fillWidth: true; spacing: 10
            PartFields { id: part; objectName: "part"; Layout.fillWidth: true; length: adj.seconds; what: adj.audio ? "audio" : "video"; note: adj.audio || adj.exact ? "" : "The video may start a few seconds early, at the nearest keyframe." }
            Check {
                visible: adj.clip && !adj.audio
                text: "Cut on the exact second (slower: the part is re-encoded)"
                checked: adj.exact; onToggled: adj.exact = checked
            }
        }

        FieldLabel { text: "Items"; visible: adj.playlist }
        ColumnLayout {
            visible: adj.playlist; Layout.fillWidth: true; spacing: 6
            RowLayout {
                spacing: 12
                Field { Layout.preferredWidth: 220; placeholderText: "1-5, 8, 10"; text: adj.items; onTextEdited: adj.items = text; Accessible.name: "Playlist items to download" }
                Txt { Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall; text: "Numbers as listed in the playlist. Leave empty for every item." }
            }
            Txt { visible: adj.itemsError.length > 0; Layout.fillWidth: true; color: Theme.scarlet; font.pixelSize: Theme.tSmall; text: adj.itemsError }
        }

        FieldLabel { text: "Subtitles"; visible: !adj.audio }
        ColumnLayout {
            visible: !adj.audio; Layout.fillWidth: true; spacing: 10
            Toggle {
                Layout.fillWidth: true
                text: "Add subtitles to the video"
                enabled: adj.subsAllowed
                checked: adj.subtitles && adj.subsAllowed
                onToggled: adj.subtitles = checked
                note: adj.clip ? "Not available for a part: subtitles come for the whole video and would be out of time." : "Only languages the site offers. If none match, the video still downloads."
            }
            RowLayout {
                visible: adj.subtitles && adj.subsAllowed
                spacing: 12
                Field { Layout.preferredWidth: 140; text: adj.subLangs; onTextEdited: adj.subLangs = text; Accessible.name: "Subtitle languages" }
                Check { text: "Include automatic captions"; checked: adj.autoSubs; onToggled: adj.autoSubs = checked }
            }
            Txt { visible: adj.langsError.length > 0; Layout.fillWidth: true; color: Theme.scarlet; font.pixelSize: Theme.tSmall; text: adj.langsError }
        }

        FieldLabel { text: "File name" }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [{ id: "profile", label: "Title + format", note: "as now" }, { id: "title", label: "Title only", note: "shortest" }, { id: "channel", label: "Channel – Title", note: "for music" }]
                delegate: Chip { required property var modelData; text: modelData.label; note: modelData.note; selected: adj.name === modelData.id; onClicked: adj.name = modelData.id }
            }
        }

        FieldLabel { text: "Speed" }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [0, 1, 2, 5, 10, 20]
                delegate: Chip { required property int modelData; text: modelData ? modelData + " MB/s" : "No limit"; note: modelData ? "at most" : "as fast as it goes"; selected: adj.rate === modelData; onClicked: adj.rate = modelData }
            }
        }
    }
}
