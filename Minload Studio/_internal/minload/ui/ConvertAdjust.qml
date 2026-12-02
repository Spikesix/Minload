import QtQuick
import QtQuick.Layouts
import "."
import "time.js" as Time

// The optional stop between Inspect and Output for local files. Closed and "No changes" by default.
// Settings apply to this batch only; choosing other files resets them.
StationPanel {
    id: adj
    objectName: "adjust"
    property var media: []
    property string fmt: "mp4"
    property bool isAudio: false
    property bool unlocked: false
    property bool expanded: false

    property bool copy: false
    property string quality: "balanced"
    property int sizeMb: 0
    property int res: 0
    property int fps: 0
    property bool normalize: false
    property bool mute: false
    property string track: ""
    property bool keepSubs: true
    onIsAudioChanged: track = ""

    function maxOf(key) { var m = 0; for (var i = 0; i < media.length; i++) m = Math.max(m, media[i][key] || 0); return m }
    readonly property real shortest: { var m = 0; for (var i = 0; i < media.length; i++) { var s = media[i].seconds || 0; if (s > 0 && (!m || s < m)) m = s } return m }
    readonly property real longest: maxOf("seconds")
    readonly property int topHeight: maxOf("height")
    readonly property real topFps: maxOf("fps")
    readonly property bool single: media.length === 1
    readonly property var tracks: single && media[0].audioTracks ? media[0].audioTracks : []
    readonly property bool manyTracks: media.some(function(m) { return (m.audioTracks || []).length > 1 })
    readonly property bool anySubs: media.some(function(m) { return (m.subtitles || 0) > 0 })
    readonly property bool lossless: ["wav", "flac"].indexOf(fmt) >= 0
    readonly property bool late: part.active && (part.start || 0) > 0

    // The clip each file would keep, for the smallest size that still leaves a watchable bitrate.
    readonly property real clipLength: {
        if (!part.active) return longest
        var until = part.end !== null ? Math.min(part.end, longest || part.end) : longest
        return Math.max(0, until - (part.start || 0))
    }
    readonly property int audioCount: {
        if (mute) return 0
        if (track !== "" && track !== "all") return 1
        var n = 1
        for (var i = 0; i < media.length; i++) n = Math.max(n, (media[i].audioTracks || []).length)
        return n
    }
    function minMb() { return clipLength > 0 ? Math.ceil((100 + 64 * audioCount) * clipLength * 1000 / (8 * 1000000 * .95)) : 0 }

    readonly property string error: part.error
    readonly property bool valid: !error.length
    readonly property bool encodes: !copy

    readonly property var value: {
        var v = {}
        if (part.active) { if (part.start) v.start = String(part.start); if (part.end !== null) v.end = String(part.end) }
        if (copy) v.copy = true
        else {
            if (quality !== "balanced" && !lossless && !(sizeMb && !isAudio)) v.quality = quality
            if (!isAudio) { if (sizeMb) v.sizeMb = sizeMb; if (res) v.height = res; if (fps) v.fps = fps }
            if (normalize) v.normalize = true
        }
        if (!isAudio && mute) v.mute = true
        if (track !== "" && !(mute && !isAudio)) v.audio = track === "all" || track === "first" ? track : parseInt(track)
        if (!isAudio && anySubs && !keepSubs) v.subtitles = false
        return v
    }
    readonly property var changes: {
        var c = []
        if (part.active) c.push("Part " + Time.clock(part.start || 0) + "–" + (part.end !== null ? Time.clock(part.end) : "end"))
        if (copy) c.push("Original quality")
        else {
            if (!isAudio && sizeMb) c.push("Up to " + sizeMb + " MB")
            else if (quality !== "balanced" && !lossless) c.push(quality === "small" ? "Smaller file" : "Higher quality")
            if (!isAudio && res) c.push(res + "p")
            if (!isAudio && fps) c.push(fps + " fps")
            if (normalize) c.push("Even volume")
        }
        if (!isAudio && mute) c.push("No sound")
        else if (track === "first") c.push("First audio track")
        else if (track !== "" && track !== "all") c.push("Audio track " + (parseInt(track) + 1))
        if (!isAudio && anySubs && !keepSubs) c.push("No subtitles")
        return c
    }
    readonly property string summaryText: !valid ? "Check the highlighted setting." : changes.length ? changes.join("  ·  ") : "No changes"
    readonly property string routeText: !valid ? "Check a setting" : !changes.length ? "No changes" : changes.length === 1 ? changes[0] : changes[0] + " +" + (changes.length - 1)

    function reset() {
        part.startText = ""; part.endText = ""; copy = false; quality = "balanced"; sizeMb = 0; res = 0; fps = 0
        normalize = false; mute = false; track = ""; keepSubs = true; expanded = false
    }

    title: "Adjust"
    stop: !unlocked ? "ahead" : !valid ? "failed" : "passed"
    open: unlocked && (expanded || !valid)
    hint: !unlocked ? "Optional. Opens once the files are inspected." : changes.length || !valid ? summaryText : "Optional: trim, size, resolution, tracks, volume."
    summary: changes.length ? summaryText : "Change only what you need. Everything else stays as Output says."
    trailing: [
        Btn { text: "Reset"; compact: true; kind: "ghost"; visible: adj.unlocked && adj.changes.length > 0; onClicked: adj.reset() },
        Btn { text: adj.open ? "Done" : adj.changes.length ? "Edit" : "Open"; compact: true; enabled: adj.unlocked && adj.valid; iconName: adj.open ? "" : "plus"; onClicked: adj.expanded = !adj.expanded }
    ]

    GridLayout {
        Layout.fillWidth: true
        columns: 2; columnSpacing: 20; rowSpacing: 14

        FieldLabel { text: "Part" }
        PartFields {
            id: part; objectName: "part"; Layout.fillWidth: true
            length: adj.shortest; what: adj.single ? "file" : "shortest file"
            note: adj.copy ? "Copied streams start at the nearest keyframe." : ""
        }

        FieldLabel { text: "Quality"; visible: !adj.lossless }
        ColumnLayout {
            visible: !adj.lossless; Layout.fillWidth: true; spacing: 10
            Toggle {
                Layout.fillWidth: true
                text: "Keep the original quality"
                note: "Copies the streams as they are when " + adj.fmt.toUpperCase() + " can hold them: no quality loss and much faster. Streams it cannot hold are re-encoded, and Activity says which."
                checked: adj.copy; onToggled: adj.copy = checked
            }
            Txt { visible: adj.copy; Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall; text: adj.isAudio ? "Bitrate and volume stay as in the original." : "Size, resolution, frame rate and volume stay as in the original." }
            Flow {
                Layout.fillWidth: true; spacing: 8
                visible: !adj.copy && !(adj.sizeMb && !adj.isAudio)
                Repeater {
                    model: [{ id: "small", label: "Smaller file" }, { id: "balanced", label: "Balanced", note: "as now" }, { id: "high", label: "Higher quality" }]
                    delegate: Chip { required property var modelData; text: modelData.label; note: modelData.note || ""; selected: adj.quality === modelData.id; onClicked: adj.quality = modelData.id }
                }
            }
        }

        FieldLabel { text: "Size"; visible: !adj.isAudio && !adj.copy }
        ColumnLayout {
            visible: !adj.isAudio && !adj.copy; Layout.fillWidth: true; spacing: 6
            Flow {
                Layout.fillWidth: true; spacing: 8
                Repeater {
                    model: [0, 10, 25, 50, 100, 500]
                    delegate: Chip {
                        required property int modelData
                        text: modelData ? "Up to " + modelData + " MB" : "Any size"
                        note: modelData === 10 ? "Discord" : modelData === 25 ? "email" : modelData ? "" : "from quality"
                        enabled: !adj.copy && (!modelData || modelData >= adj.minMb())
                        selected: adj.sizeMb === modelData && !adj.copy
                        onClicked: adj.sizeMb = modelData
                    }
                }
            }
            Txt {
                Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall
                text: adj.minMb() > 10 ? "Smaller sizes are greyed out: " + Time.clock(adj.clipLength) + " of video needs at least " + adj.minMb() + " MB to stay watchable. A part makes it smaller." : "The bitrate is worked out from the length, so the file lands just under the size."
            }
        }

        FieldLabel { text: "Resolution"; visible: !adj.isAudio && !adj.copy }
        Flow {
            visible: !adj.isAudio && !adj.copy; Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [0, 2160, 1440, 1080, 720, 480, 360].filter(function(h) { return !h || !adj.topHeight || h < adj.topHeight })
                delegate: Chip {
                    required property int modelData
                    text: modelData ? modelData + "p" : "Original"; note: modelData ? "" : (adj.topHeight ? adj.topHeight + "p" : "")
                    enabled: !adj.copy; selected: adj.res === modelData && !adj.copy; onClicked: adj.res = modelData
                }
            }
        }

        FieldLabel { text: "Frame rate"; visible: !adj.isAudio && !adj.copy && adj.topFps > 25 }
        Flow {
            visible: !adj.isAudio && !adj.copy && adj.topFps > 25; Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [0, 60, 30, 24].filter(function(f) { return !f || f < adj.topFps - .5 })
                delegate: Chip {
                    required property int modelData
                    text: modelData ? modelData + " fps" : "Original"; note: modelData ? "" : Math.round(adj.topFps) + " fps"
                    enabled: !adj.copy; selected: adj.fps === modelData && !adj.copy; onClicked: adj.fps = modelData
                }
            }
        }

        FieldLabel { text: "Sound"; visible: !adj.isAudio || !adj.copy }
        ColumnLayout {
            visible: !adj.isAudio || !adj.copy
            Layout.fillWidth: true; spacing: 10
            Toggle {
                Layout.fillWidth: true; visible: !adj.isAudio
                text: "Remove the sound"; checked: adj.mute; onToggled: adj.mute = checked
            }
            Toggle {
                Layout.fillWidth: true
                visible: !(adj.mute && !adj.isAudio) && !adj.copy
                text: "Even out the volume"
                note: adj.copy ? "Needs re-encoding, so it is off while the original quality is kept." : "Brings quiet and loud recordings to the same listening level."
                enabled: !adj.copy; checked: adj.normalize && !adj.copy; onToggled: adj.normalize = checked
            }
        }

        FieldLabel { text: "Audio tracks"; visible: adj.manyTracks && !(adj.mute && !adj.isAudio) && (!adj.isAudio || adj.single) }
        ColumnLayout {
            visible: adj.manyTracks && !(adj.mute && !adj.isAudio) && (!adj.isAudio || adj.single)
            Layout.fillWidth: true; spacing: 6
            Flow {
                Layout.fillWidth: true; spacing: 8
                Repeater {
                    model: {
                        var out = adj.isAudio ? [] : [{ id: "", label: "All tracks" }]
                        if (adj.single) for (var i = 0; i < adj.tracks.length; i++) out.push({ id: i === 0 && adj.isAudio ? "" : String(i), label: adj.tracks[i].label })
                        else out.push({ id: "first", label: "First track only" })
                        return out
                    }
                    delegate: Chip { required property var modelData; text: modelData.label; selected: adj.track === modelData.id; onClicked: adj.track = modelData.id }
                }
            }
            Txt { Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall; text: adj.isAudio ? "An audio file holds one track. Choose which." : "Films often carry one track per language." }
        }

        FieldLabel { text: "Subtitles"; visible: !adj.isAudio && adj.anySubs }
        Toggle {
            visible: !adj.isAudio && adj.anySubs; Layout.fillWidth: true
            text: "Keep the subtitles"
            enabled: !adj.late
            checked: adj.keepSubs && !adj.late; onToggled: adj.keepSubs = checked
            note: adj.late ? "Left out of a part that starts later: their timing cannot be kept." : adj.fmt === "mkv" ? "MKV keeps every subtitle track." : adj.fmt === "avi" ? "AVI cannot hold subtitles. MKV keeps them." : "Text subtitles are kept. Picture subtitles (from Blu-ray or DVD) need MKV."
        }
    }
}
