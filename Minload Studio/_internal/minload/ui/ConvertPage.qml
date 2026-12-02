import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes
import "."

Item {
    id: page
    property var shell
    readonly property int lane: 900
    readonly property string title: "Convert"
    readonly property string subtitle: "Re-encode local files. Originals are never touched."

    property var files: []
    property string fmt: ""
    property string queuedKey: ""
    readonly property string key: files.map(function(u) { return String(u) }).join("|")

    readonly property var videoFormats: [
        { id: "mp4", note: "H.264 + AAC" }, { id: "mkv", note: "H.264, any tracks" }, { id: "mov", note: "for Apple apps" },
        { id: "webm", note: "VP9, slower" }, { id: "avi", note: "legacy players" } ]
    readonly property var audioFormats: [
        { id: "mp3", note: "VBR, universal" }, { id: "m4a", note: "AAC 192k" }, { id: "opus", note: "128k, efficient" },
        { id: "ogg", note: "Vorbis" }, { id: "flac", note: "lossless" }, { id: "wav", note: "PCM 16-bit" } ]

    readonly property bool hasFiles: files.length > 0
    readonly property bool tooMany: files.length > 20
    readonly property bool inspecting: backend.inspectingLocal
    readonly property bool failed: !!backend.localError
    readonly property bool inspected: backend.localMedia.length > 0 && backend.localMedia.length === files.length && !failed
    readonly property bool anyAudioOnly: backend.localMedia.some(function(x) { return !x.video })
    readonly property bool anySilent: backend.localMedia.some(function(x) { return !x.audio })
    readonly property bool videoAllowed: inspected && !anyAudioOnly
    readonly property string effectiveFmt: fmt.length ? fmt : (videoAllowed ? "mp4" : "mp3")
    readonly property bool isAudioFmt: audioFormats.some(function(f) { return f.id === effectiveFmt })
    readonly property bool fmtValid: inspected && (isAudioFmt ? !anySilent : videoAllowed)

    readonly property var batchIds: queuedKey.length > 0 && queuedKey === key ? (backend.batches["Convert"] || []) : []
    readonly property var batchJobs: backend.jobs.filter(function(j) { return batchIds.indexOf(j.id) >= 0 })
    readonly property var finals: ["Completed", "Failed", "Cancelled"]
    readonly property bool batchActive: batchJobs.some(function(j) { return finals.indexOf(j.status) < 0 })
    readonly property bool batchDone: batchJobs.length > 0 && !batchActive
    readonly property int batchSaved: batchJobs.filter(function(j) { return j.status === "Completed" }).length
    readonly property int batchCancelled: batchJobs.filter(function(j) { return j.status === "Cancelled" }).length
    readonly property real batchProgress: {
        if (!batchJobs.length) return 0
        var t = 0
        for (var i = 0; i < batchJobs.length; i++) { var j = batchJobs[i]; t += finals.indexOf(j.status) >= 0 || j.status === "Processing" ? 100 : Math.max(0, j.progress) }
        return t / batchJobs.length
    }
    readonly property string lastOutput: { for (var i = batchJobs.length - 1; i >= 0; i--) if (batchJobs[i].output) return batchJobs[i].output; return "" }

    readonly property var stops: [
        hasFiles && !tooMany ? "passed" : "current",
        !hasFiles || tooMany ? "ahead" : failed ? "failed" : inspected ? "passed" : "current",
        adjust.stop,
        !inspected ? "ahead" : batchIds.length ? "passed" : "current",
        !batchIds.length ? "ahead" : batchActive ? "working" : "passed",
        !batchDone ? "ahead" : batchSaved === 0 ? (batchCancelled === batchJobs.length ? "warn" : "failed") : "current"
    ]
    function base(p) { var parts = decodeURIComponent(String(p)).split(/[\\/]/).filter(function(x) { return x.length }); return parts.length ? parts[parts.length - 1] : p }
    function choose(urls) {
        files = urls; fmt = ""; adjust.reset(); backend.clearLocal()
        if (urls.length && urls.length <= 20) backend.inspectLocal(urls)
    }
    function removeAt(i) { var next = files.slice(); next.splice(i, 1); choose(next) }
    function reset() { choose([]); queuedKey = "" }
    function start() {
        if (!adjust.valid) { adjust.expanded = true; scrollTo(adjust); return }
        if (backend.convert(files, backend.folder, effectiveFmt, adjust.value)) { queuedKey = key; shell.revealActivity() }
    }
    function scrollTo(item) {
        if (!item) return
        glide.stop(); glide.to = Math.max(0, Math.min(item.y - 12, flick.contentHeight - flick.height)); glide.start()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        Item {
            Layout.fillWidth: true; Layout.preferredHeight: route.implicitHeight + 18
            RouteStrip {
                id: route
                width: Math.min(900, parent.width - 56); x: (parent.width - width) / 2; y: 4
                labels: ["Files", "Inspect", "Adjust", "Output", "Queue", "Saved"]
                states: page.stops
                details: [
                    !page.hasFiles ? "Drop or choose files" : page.tooMany ? page.files.length + " files, 20 max" : page.files.length + (page.files.length === 1 ? " file" : " files"),
                    page.inspecting ? "FFprobe is reading…" : page.failed ? "Could not read" : page.inspected ? (page.anyAudioOnly ? "Audio sources" : "Streams checked") : "",
                    page.inspected ? adjust.routeText : "",
                    page.inspected ? page.effectiveFmt.toUpperCase() + (page.isAudioFmt ? " audio" : " video") : "",
                    page.batchActive ? Math.round(page.batchProgress) + "% · " + page.batchJobs.length + (page.batchJobs.length === 1 ? " job" : " jobs") : page.batchIds.length ? (page.batchSaved === page.batchJobs.length ? "Done" : page.batchCancelled > 0 && page.batchSaved + page.batchCancelled === page.batchJobs.length ? "Stopped" : (page.batchJobs.length - page.batchSaved - page.batchCancelled) + " failed") : "",
                    page.batchDone ? (page.batchSaved === page.batchJobs.length ? "In " + page.base(backend.folder) : page.batchCancelled === page.batchJobs.length ? "Cancelled" : page.batchSaved + " of " + page.batchJobs.length + " saved") : ""
                ]
                train: page.batchActive ? page.batchProgress : -1
                onStationClicked: function(i) {
                    if (i === 0) { page.scrollTo(sourcePanel); if (!page.hasFiles) page.shell.chooseFiles() }
                    else if (i === 1) page.scrollTo(inspectPanel)
                    else if (i === 2) { if (adjust.unlocked) adjust.expanded = true; page.scrollTo(adjust) }
                    else if (i === 3) page.scrollTo(outputPanel)
                    else if (i === 4) page.shell.revealActivity()
                    else if (page.lastOutput) backend.revealOutput(page.lastOutput)
                }
            }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }

        Flickable {
            id: flick
            Layout.fillWidth: true; Layout.fillHeight: true
            clip: true
            contentHeight: column.implicitHeight + 56
            boundsBehavior: Flickable.StopAtBounds
            NumberAnimation { id: glide; target: flick; property: "contentY"; duration: Theme.slow; easing.type: Easing.OutCubic }
            ScrollBar.vertical: Scroller {}

            ColumnLayout {
                id: column
                width: Math.min(900, flick.width - 56); x: (flick.width - width) / 2; y: 24
                spacing: 14

                SetupCallout { Layout.fillWidth: true; visible: !backend.readyConvert; shell: page.shell; needs: "FFmpeg and FFprobe" }

                Transit { Layout.fillWidth: true; visible: page.batchActive; jobs: page.batchJobs }

                Arrival {
                    Layout.fillWidth: true
                    visible: page.batchDone
                    total: page.batchJobs.length; saved: page.batchSaved; cancelled: page.batchCancelled
                    onAgain: page.start()
                    output: page.lastOutput; folder: backend.folder
                    againText: "Convert more"
                    onAnother: page.reset()
                    onShowActivity: page.shell.revealActivity()
                }

                StationPanel {
                    id: sourcePanel
                    Layout.fillWidth: true
                    title: "Files"; stop: page.stops[0]; open: true
                    summary: "Up to 20 audio or video files per batch."
                    Item {
                        Layout.fillWidth: true; Layout.preferredHeight: page.hasFiles ? 64 : 168
                        Behavior on Layout.preferredHeight { enabled: !Theme.reduce; NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
                        Rectangle {
                            anchors.fill: parent; radius: Theme.radiusPanel
                            color: drop.containsDrag ? Theme.petrolWash : Theme.inset
                            Behavior on color { ColorAnimation { duration: Theme.fast } }
                        }
                        Shape {
                            anchors.fill: parent
                            preferredRendererType: Shape.CurveRenderer
                            ShapePath {
                                strokeColor: drop.containsDrag ? Theme.petrol : Theme.lineStrong
                                strokeWidth: drop.containsDrag ? 2 : 1.5
                                strokeStyle: ShapePath.DashLine; dashPattern: [5, 4]
                                fillColor: "transparent"
                                PathRectangle { x: 1; y: 1; width: sourcePanel.width - 42; height: (page.hasFiles ? 64 : 168) - 2; radius: Theme.radiusPanel }
                            }
                        }
                        DropArea {
                            id: drop
                            anchors.fill: parent
                            keys: ["text/uri-list"]
                            onDropped: function(e) {
                                var local = (e.urls || []).filter(function(u) { return String(u).indexOf("file:") === 0 })
                                if (local.length) { page.choose(local); e.acceptProposedAction() }
                            }
                        }
                        ColumnLayout {
                            visible: !page.hasFiles
                            anchors.centerIn: parent; spacing: 10
                            Icon { name: "drop"; size: 30; color: drop.containsDrag ? Theme.petrolHi : Theme.ink2; Layout.alignment: Qt.AlignHCenter }
                            Text { text: drop.containsDrag ? "Release to add these files" : "Drop audio or video files here"; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold; Layout.alignment: Qt.AlignHCenter }
                            Btn { text: "Choose files…"; kind: "primary"; iconName: "file"; Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 4; onClicked: page.shell.chooseFiles() }
                        }
                        RowLayout {
                            visible: page.hasFiles
                            anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 12
                            spacing: 12
                            Icon { name: "file"; size: 20; color: Theme.petrolHi }
                            Text {
                                Layout.fillWidth: true
                                text: page.files.length === 1 ? page.base(page.files[0]) : page.files.length + " files selected"
                                color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold; elide: Text.ElideMiddle
                            }
                            Btn { text: "Choose others…"; compact: true; onClicked: page.shell.chooseFiles() }
                            Btn { text: "Clear"; compact: true; kind: "ghost"; iconName: "x"; onClicked: page.reset() }
                        }
                    }
                    Txt {
                        visible: page.tooMany; Layout.fillWidth: true
                        color: Theme.scarlet; font.pixelSize: Theme.tSmall
                        text: page.files.length + " files selected. Choose up to 20 per batch."
                    }
                }

                StationPanel {
                    id: inspectPanel
                    Layout.fillWidth: true
                    title: "Inspect"; stop: page.stops[1]
                    open: page.hasFiles && !page.tooMany
                    hint: "Each file's streams are read before you choose an output."
                    summary: page.inspecting ? "FFprobe is reading streams and grabbing a frame." : page.inspected ? (page.anyAudioOnly ? "Audio-only sources convert to audio formats." : "Video and audio streams found.") : ""

                    Callout {
                        visible: page.failed && !page.inspecting
                        Layout.fillWidth: true
                        tone: "scarlet"; iconName: "alert"
                        heading: "A file could not be read"
                        text: backend.localError
                        Btn { text: "Try again"; iconName: "retry"; compact: true; onClicked: backend.inspectLocal(page.files) }
                    }
                    Repeater {
                        model: page.tooMany ? [] : page.files
                        delegate: RowLayout {
                            id: fileRow
                            required property var modelData
                            required property int index
                            readonly property var meta: backend.localMedia[index] || null
                            Layout.fillWidth: true; spacing: 14
                            Item {
                                Layout.preferredWidth: 104; Layout.preferredHeight: 58
                                Skeleton { anchors.fill: parent; radius: 6; visible: page.inspecting }
                                Thumb {
                                    anchors.fill: parent; r: 6; visible: !page.inspecting
                                    source: fileRow.meta && fileRow.meta.thumbnail ? "file:///" + fileRow.meta.thumbnail.replace(/\\/g, "/") : ""
                                    fallback: fileRow.meta && !fileRow.meta.video ? "audio" : "video"
                                    badge: fileRow.meta ? fileRow.meta.duration : ""
                                }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 4
                                Text { Layout.fillWidth: true; text: page.base(fileRow.modelData); color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold; elide: Text.ElideMiddle }
                                Text {
                                    Layout.fillWidth: true
                                    text: !fileRow.meta ? (page.inspecting ? "Reading…" : "") : [fileRow.meta.dimensions, fileRow.meta.video ? fileRow.meta.codec : "", fileRow.meta.audioCodec, fileRow.meta.rate, fileRow.meta.size].filter(function(x) { return !!x }).join("  ·  ")
                                    color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 }; elide: Text.ElideRight
                                }
                            }
                            Tag { visible: !!fileRow.meta && fileRow.meta.video; text: "Video"; iconName: "video"; tone: "petrol" }
                            Tag { visible: !!fileRow.meta && !fileRow.meta.video && fileRow.meta.audio; text: "Audio"; iconName: "audio" }
                            Tag { visible: !!fileRow.meta && !fileRow.meta.audio; text: "No audio"; tone: "amber" }
                            Btn { compact: true; kind: "ghost"; iconName: "x"; tip: "Remove from batch"; enabled: !page.inspecting; onClicked: page.removeAt(fileRow.index) }
                        }
                    }
                }

                ConvertAdjust {
                    id: adjust
                    Layout.fillWidth: true
                    unlocked: page.inspected
                    media: page.inspected ? backend.localMedia : []
                    fmt: page.effectiveFmt; isAudio: page.isAudioFmt
                }

                StationPanel {
                    id: outputPanel
                    Layout.fillWidth: true
                    title: "Output"; stop: page.stops[3]
                    open: page.inspected
                    hint: "Unlocks once the files are inspected."
                    summary: "Each file gets a new name if one already exists."

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2; columnSpacing: 20; rowSpacing: 14
                        FieldLabel { text: "Video" }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 6
                            Flow {
                                Layout.fillWidth: true; spacing: 8
                                Repeater {
                                    model: page.videoFormats
                                    delegate: Chip {
                                        required property var modelData
                                        text: modelData.id.toUpperCase(); note: modelData.note
                                        enabled: page.videoAllowed
                                        selected: page.effectiveFmt === modelData.id
                                        onClicked: page.fmt = modelData.id
                                    }
                                }
                            }
                            Txt { visible: page.anyAudioOnly; tone: 3; font.pixelSize: Theme.tMeta; text: "Unavailable: at least one file has no video stream." }
                        }
                        FieldLabel { text: "Audio" }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 6
                            Flow {
                                Layout.fillWidth: true; spacing: 8
                                Repeater {
                                    model: page.audioFormats
                                    delegate: Chip {
                                        required property var modelData
                                        text: modelData.id.toUpperCase(); note: modelData.note
                                        enabled: page.inspected && !page.anySilent
                                        selected: page.effectiveFmt === modelData.id
                                        onClicked: page.fmt = modelData.id
                                    }
                                }
                            }
                            Txt { visible: page.anySilent; tone: 3; font.pixelSize: Theme.tMeta; text: "Unavailable: at least one file has no audio stream." }
                        }
                        FieldLabel { text: "Save to" }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            PathField { path: backend.folder; iconName: "folder"; Layout.fillWidth: true; Accessible.description: "Output folder" }
                            Btn { text: "Change…"; onClicked: page.shell.chooseOutputFolder() }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 16
                        Txt {
                            Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall
                            text: page.files.length + (page.files.length === 1 ? " file" : " files") + " → " + page.effectiveFmt.toUpperCase() + " in " + page.base(backend.folder)
                        }
                        Btn {
                            kind: "primary"; iconName: "convert"; implicitHeight: 44
                            text: "Convert " + (page.files.length === 1 ? "file" : page.files.length + " files")
                            enabled: page.fmtValid && backend.readyConvert && !backend.installing && !page.inspecting && adjust.valid
                            onClicked: page.start()
                        }
                    }
                }
            }
        }
    }
}
