import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

Item {
    id: page
    property var shell
    readonly property int lane: 900
    readonly property string title: "Download"
    readonly property string subtitle: "Paste a link, see what it is, choose how to keep it."

    property bool audio: false
    property bool skip: false
    property string queuedText: ""
    property string fmt: audio ? audioFormats[0].id : videoFormats[0].id
    property string quality: "Best"
    property var info: ({ count: 0, unique: 0, invalid: [] })
    // Playlists read from a NewPipe backup, a Takeout or LastWave export, or a share link: [{name, count, search, picked}]
    property var lists: []
    property var listSources: []
    readonly property string listSource: listSources.join("\n")
    readonly property bool fromFile: lists.length > 0
    readonly property var pickedLists: lists.map(function(l, i) { return { index: i, name: l.name, picked: l.picked } }).filter(function(l) { return l.picked })
    property int waited: 0
    Timer { interval: 1000; repeat: true; running: page.inspecting; onTriggered: page.waited++ }
    onInspectingChanged: waited = 0

    readonly property var videoFormats: [
        { id: "mp4", note: "plays anywhere" }, { id: "mkv", note: "keeps all tracks" }, { id: "webm", note: "open format" } ]
    readonly property var audioFormats: [
        { id: "mp3", note: "universal" }, { id: "m4a", note: "AAC, compact" }, { id: "opus", note: "YouTube's own, not re-encoded" },
        { id: "flac", note: "lossless" }, { id: "wav", note: "uncompressed" }, { id: "webm", note: "original stream" } ]
    readonly property var heightNotes: ({ "2160p": "4K", "1440p": "QHD", "1080p": "Full HD", "720p": "HD", "480p": "SD", "360p": "low" })
    readonly property var videoQualities: {
        var all = ["2160p", "1440p", "1080p", "720p", "480p", "360p"], hs = backend.preview.heights || [], top = hs.length ? hs[0] : 0
        return ["Best"].concat(all.filter(function(q) { return !top || parseInt(q) <= top }))
    }
    readonly property bool fixedAudioQuality: ["webm", "wav", "flac"].indexOf(fmt) >= 0
    // Remembered between sessions. WAV and WebM have no place for a picture, so the cover switch rests there.
    readonly property var extras: backend.downloadExtras
    readonly property bool coverFits: ["wav", "webm"].indexOf(fmt) < 0
    readonly property var audioQualities: fixedAudioQuality ? ["Best"] : ["Best", "320", "256", "192", "128"]

    readonly property bool hasLinks: fromFile || info.count > 0 && info.invalid.length === 0
    readonly property bool previewed: !!backend.preview.title
    readonly property bool inspecting: backend.inspectingRemote
    readonly property bool failed: !!backend.remoteError && !skip
    readonly property bool ready: fromFile ? pickedLists.length > 0 : (previewed || skip) && !inspecting
    readonly property string sourceKey: fromFile ? "lists:" + listSource : links.text
    // Everything queued from this page that is still followed: a new source can be queued while earlier ones run.
    property var batchIds: []
    readonly property bool queuedThis: queuedText.length > 0 && queuedText === sourceKey
    readonly property var batchJobs: backend.jobs.filter(function(j) { return batchIds.indexOf(j.id) >= 0 })
    readonly property var finals: ["Completed", "Failed", "Cancelled"]
    readonly property bool batchActive: batchJobs.some(function(j) { return finals.indexOf(j.status) < 0 })
    readonly property bool batchDone: batchJobs.length > 0 && !batchActive
    readonly property int batchSaved: batchJobs.filter(function(j) { return j.status === "Completed" }).length
    readonly property int batchCancelled: batchJobs.filter(function(j) { return j.status === "Cancelled" }).length
    readonly property real batchProgress: {
        if (!batchJobs.length) return 0
        var t = 0
        for (var i = 0; i < batchJobs.length; i++) {
            var j = batchJobs[i]
            t += finals.indexOf(j.status) >= 0 || j.status === "Processing" ? 100 : Math.max(0, j.progress)
        }
        return t / batchJobs.length
    }
    readonly property string lastOutput: { for (var i = batchJobs.length - 1; i >= 0; i--) if (batchJobs[i].output) return batchJobs[i].output; return "" }

    readonly property var stops: [
        hasLinks ? "passed" : "current",
        !hasLinks ? "ahead" : fromFile ? (ready ? "passed" : "current") : failed ? "failed" : previewed ? "passed" : skip ? "warn" : "current",
        adjust.stop,
        !hasLinks || !ready ? "ahead" : queuedThis ? "passed" : "current",
        !batchIds.length ? "ahead" : batchActive ? "working" : "passed",
        !batchDone ? "ahead" : batchSaved === 0 ? (batchCancelled === batchJobs.length ? "warn" : "failed") : "current"
    ]
    function folderName(p) { var parts = String(p).split(/[\\/]/).filter(function(x) { return x.length }); return parts.length ? parts[parts.length - 1] : p }
    function fileName(p) { return folderName(p) }
    function reset() { lists = []; listSources = []; if (!batchActive) batchIds = []; links.text = ""; queuedText = ""; skip = false; adjust.reset(); backend.clearRemote(); links.forceActiveFocus() }
    function preview() { if (/^https?:\/\/(www\.|m\.)?youtube\.com\/watch_videos\?/.test(links.text.trim())) loadLists([links.text.trim()]); else if (hasLinks && !inspecting) { skip = false; backend.inspectRemote(links.text, playlist.checked) } }
    function scrollTo(item) {
        if (!item) return
        glide.stop(); glide.to = Math.max(0, Math.min(item.y - 12, flick.contentHeight - flick.height)); glide.start()
    }
    // Sources add up until Clear: the whole list is read again, so each row keeps pointing at the right playlist.
    function loadLists(sources) {
        var all = listSources.concat(sources.filter(function(x) { return listSources.indexOf(x) < 0 }))
        var found = backend.loadPlaylists(all)
        if (!found.length) return
        // One playlist is surely the one wanted; from a whole backup, the user ticks what to keep.
        if (!audio) { audio = true; fmt = audioFormats[0].id; quality = "Best" }   // saved playlists are music, almost always
        // Already listed playlists keep their tick; new ones are ticked when they are the only one, or when an earlier
        // download of them is missing songs (an update). Playlists never downloaded wait for a tick.
        var before = {}
        lists.forEach(function(l) { before[l.name] = l.picked })
        lists = found.map(function(l, i) {
            var st = backend.playlistStatus(i, l.name, backend.folder, audio ? "Audio" : "Video", fmt, quality)
            var picked = l.name in before ? before[l.name] : found.length === 1 || st.saved > 0 && (st.new > 0 || st.removed > 0)
            return Object.assign({ picked: picked }, l)
        })
        listSources = all; queuedText = ""; skip = false; backend.clearRemote(); scrollTo(inspectPanel)
    }
    function queuePlaylists(options, prune) {
        if (backend.downloadPlaylists(pickedLists, backend.folder, audio ? "Audio" : "Video", fmt, quality, dedupe.checked, options, prune)) {
            // The source is cleared at once, so the next backup or export can be dropped while these download.
            batchIds = backend.batches["Download"] || []; lists = []; listSources = []; queuedText = ""; shell.revealActivity()
        }
    }
    function setList(i, key, value) { var next = lists.slice(); next[i] = Object.assign({}, next[i]); next[i][key] = value; lists = next }
    function start() {
        if (!adjust.valid) { adjust.expanded = true; scrollTo(adjust); return }
        var options = Object.assign({}, adjust.value)
        if (extras.metadata) options.metadata = true
        if (extras.cover && coverFits) options.cover = true
        if (extras.coverFile) options.coverFile = true
        if (fromFile) {
            // Songs dropped from a playlist since its last download are shown first, to be moved away or kept.
            var stale = backend.staleSongs(pickedLists, backend.folder)
            if (stale.length) { pruneSheet.stale = stale; pruneSheet.options = options; pruneSheet.open() }
            else queuePlaylists(options, false)
            return
        }
        if (backend.download(links.text, backend.folder, audio ? "Audio" : "Video", fmt, quality, playlist.checked, dedupe.checked, options)) {
            queuedText = links.text; batchIds = backend.batches["Download"] || []; shell.revealActivity()
        }
    }
    function focusLinks() { links.forceActiveFocus() }
    function load(source, kindAudio) { links.text = source; audio = kindAudio; skip = false; backend.clearRemote(); links.forceActiveFocus() }

    Sheet {
        id: pruneSheet
        property var stale: []
        property var options: ({})
        readonly property int total: stale.reduce(function(t, r) { return t + r.songs.length }, 0)
        title: total + (total === 1 ? " song is" : " songs are") + " no longer in " + (stale.length === 1 ? "this playlist" : "these playlists")
        message: "They were removed from the playlist since its last download. A song put back later is downloaded again."
        confirmText: "Download"
        Txt {
            Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall
            text: pruneSheet.stale.map(function(r) { return r.name + ": " + r.songs.slice(0, 5).join(", ") + (r.songs.length > 5 ? " and " + (r.songs.length - 5) + " more" : "") }).join("\n")
        }
        Check { id: pruneCheck; checked: true; text: "Move them to the Trash" }
        onConfirmed: page.queuePlaylists(options, pruneCheck.checked)
    }

    Connections {
        target: backend
        function onPreviewChanged() { if (page.previewed && !backend.preview.playlist && backend.preview.video === false) page.audio = true }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        Item {
            Layout.fillWidth: true; Layout.preferredHeight: route.implicitHeight + 18
            RouteStrip {
                id: route
                width: Math.min(900, parent.width - 56); x: (parent.width - width) / 2; y: 4
                labels: ["Source", "Inspect", "Adjust", "Output", "Queue", "Saved"]
                states: page.stops
                details: [
                    page.fromFile ? page.lists.length + (page.lists.length === 1 ? " playlist" : " playlists") : page.info.count === 0 ? "Paste a link" : page.info.invalid.length ? "Line " + page.info.invalid[0] + " is not a link" : page.info.unique + (page.info.unique === 1 ? " link" : " links"),
                    page.fromFile ? page.pickedLists.length + " ticked" : page.inspecting ? (backend.inspectStage || "Reading the source") + "…" : page.failed ? "Could not read it" : page.previewed ? (backend.preview.duration || "") : page.skip ? "Skipped" : page.hasLinks ? "Ready to preview" : "",
                    page.ready && page.hasLinks ? adjust.routeText : "",
                    page.ready && page.hasLinks ? (page.audio ? "Audio" : "Video") + " · " + page.fmt.toUpperCase() + (page.quality !== "Best" ? " · " + page.quality : "") : "",
                    page.batchActive ? Math.round(page.batchProgress) + "% · " + page.batchJobs.length + (page.batchJobs.length === 1 ? " job" : " jobs") : page.batchIds.length ? (page.batchSaved === page.batchJobs.length ? "Done" : page.batchCancelled > 0 && page.batchSaved + page.batchCancelled === page.batchJobs.length ? "Stopped" : (page.batchJobs.length - page.batchSaved - page.batchCancelled) + " failed") : "",
                    page.batchDone ? (page.batchSaved === page.batchJobs.length ? "In " + page.folderName(backend.folder) : page.batchCancelled === page.batchJobs.length ? "Cancelled" : page.batchSaved + " of " + page.batchJobs.length + " saved") : ""
                ]
                train: page.batchActive ? page.batchProgress : -1
                onStationClicked: function(i) {
                    if (i === 0) { page.scrollTo(sourcePanel); links.forceActiveFocus() }
                    else if (i === 1) { page.scrollTo(inspectPanel); if (page.hasLinks && !page.previewed && !page.skip) page.preview() }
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

                SetupCallout { Layout.fillWidth: true; visible: !backend.readyDownload; shell: page.shell; needs: "yt-dlp, FFmpeg and FFprobe" }

                Transit { Layout.fillWidth: true; visible: page.batchActive; jobs: page.batchJobs }

                Arrival {
                    Layout.fillWidth: true
                    visible: page.batchDone
                    total: page.batchJobs.length; saved: page.batchSaved; cancelled: page.batchCancelled
                    onAgain: page.start()
                    output: page.lastOutput; folder: backend.folder
                    onAnother: page.reset()
                    onShowActivity: page.shell.revealActivity()
                }

                StationPanel {
                    id: sourcePanel
                    Layout.fillWidth: true
                    title: "Source"; stop: page.stops[0]; open: true
                    summary: page.fromFile ? "Each ticked playlist goes to its own folder." : page.info.count > 1 ? "Every link is queued; the first one is previewed." : "One link per line. Playlists and channels work too, or drop a NewPipe backup or playlist export."
                    RowLayout {
                        visible: page.fromFile
                        Layout.fillWidth: true; spacing: 12
                        DropArea {
                            parent: sourcePanel;   // the whole panel takes a drop, not just this row
                            anchors.fill: parent; keys: ["text/uri-list"]; enabled: page.fromFile
                            onDropped: function(e) {
                                var local = (e.urls || []).filter(function(u) { return String(u).indexOf("file:") === 0 })
                                if (local.length) { page.loadLists(local.map(String)); e.acceptProposedAction() }
                            }
                        }
                        Icon { name: "playlist"; size: 20; color: Theme.petrolHi }
                        Text {
                            Layout.fillWidth: true; elide: Text.ElideMiddle
                            text: page.listSource.indexOf("\n") >= 0 ? page.listSource.split("\n").length + " sources" : page.fileName(decodeURIComponent(page.listSource))
                            color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold
                        }
                        Btn { text: "Add…"; iconName: "playlist"; compact: true; kind: "ghost"; onClicked: page.shell.choosePlaylists() }
                        Btn { text: "Clear"; iconName: "x"; compact: true; kind: "ghost"; onClicked: page.reset() }
                    }
                    Rectangle {
                        visible: !page.fromFile
                        Layout.fillWidth: true; Layout.preferredHeight: 118
                        DropArea {
                            anchors.fill: parent; keys: ["text/uri-list"]
                            onDropped: function(e) {
                                var local = (e.urls || []).filter(function(u) { return String(u).indexOf("file:") === 0 })
                                if (local.length) { page.loadLists(local.map(String)); e.acceptProposedAction() }
                            }
                        }
                        radius: Theme.radius; color: Theme.inset
                        border.width: links.activeFocus ? 2 : 1
                        border.color: page.info.invalid.length ? Theme.scarletLine : links.activeFocus ? Theme.petrol : Theme.line
                        Behavior on border.color { ColorAnimation { duration: Theme.fast } }
                        ScrollView {
                            id: linkScroll
                            anchors.fill: parent; anchors.rightMargin: 104; anchors.margins: 2
                            TextArea {
                                id: links
                                objectName: "sourceLinks"
                                placeholderText: "https://www.youtube.com/watch?v=…"
                                placeholderTextColor: Theme.ink3
                                wrapMode: TextEdit.WrapAnywhere
                                selectByMouse: true
                                color: Theme.ink; selectionColor: Theme.petrolDeep; selectedTextColor: Theme.ink
                                font.family: Theme.mono; font.pixelSize: 13
                                leftPadding: 12; topPadding: 12; rightPadding: 8
                                background: null
                                Accessible.name: "Media links, one per line"
                                onTextChanged: { if (!page.batchActive) page.batchIds = []; page.info = backend.validateLinks(text); page.skip = false; adjust.reset(); backend.clearRemote() }
                                Keys.onPressed: function(e) {
                                    if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && (e.modifiers & Qt.ControlModifier)) {
                                        e.accepted = true
                                        if (page.ready && backend.readyDownload) page.start(); else page.preview()
                                    }
                                }
                            }
                        }
                        Column {
                            anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 8
                            spacing: 6
                            Btn { text: "Paste"; iconName: "paste"; compact: true; width: 88; onClicked: { var t = backend.clipboard(); if (t.length) links.text = t; links.forceActiveFocus() } }
                            Btn { text: "Clear"; iconName: "x"; compact: true; kind: "ghost"; width: 88; visible: links.text.length > 0; onClicked: page.reset() }
                        }
                    }
                    Txt {
                        visible: page.info.invalid.length > 0
                        Layout.fillWidth: true
                        color: Theme.scarlet; font.pixelSize: Theme.tSmall
                        text: "Line " + page.info.invalid.join(", ") + (page.info.invalid.length === 1 ? " is" : " are") + " not an http(s) link. Fix or remove it to continue."
                    }
                    RowLayout {
                        visible: !page.fromFile
                        Layout.fillWidth: true; spacing: 10
                        Toggle { id: playlist; text: "Include the whole playlist"; note: "When a link sits inside a playlist, queue every item."; Layout.fillWidth: true; onToggled: { page.skip = false; backend.clearRemote() } }
                        Btn { text: "Skip preview"; kind: "ghost"; visible: page.hasLinks && !page.fromFile && !page.ready && !page.inspecting && !page.failed; enabled: backend.readyDownload; onClicked: { page.skip = true; page.scrollTo(outputPanel) } }
                        Btn { text: "Playlist file…"; iconName: "playlist"; kind: "ghost"; visible: !page.fromFile && !page.hasLinks; onClicked: page.shell.choosePlaylists() }
                        Btn {
                            visible: !page.fromFile
                            text: page.inspecting ? "Reading…" : page.previewed ? "Preview again" : "Preview"
                            busy: page.inspecting
                            iconName: "preview"; kind: page.previewed || page.skip || page.failed ? "secondary" : "primary"
                            enabled: page.hasLinks && !!backend.engines["yt-dlp"] && !backend.installing && !page.inspecting
                            onClicked: page.preview()
                        }
                    }
                }

                StationPanel {
                    id: inspectPanel
                    Layout.fillWidth: true
                    title: "Inspect"; stop: page.stops[1]
                    open: page.fromFile || page.hasLinks && (page.inspecting || page.previewed || page.failed || page.skip)
                    hint: page.hasLinks ? "Preview the first link to check title, length and quality." : "Unlocks when a link is in place."
                    summary: page.fromFile ? "Tick the playlists to download. The name is the folder, and the album of songs that have none." : page.inspecting ? "yt-dlp is reading the link." : page.previewed ? (page.info.unique > 1 ? "First of " + page.info.unique + " links." : backend.preview.site ? "From " + backend.preview.site : "") : ""

                    // live status while the engine works: what it is doing, for how long, and a way out if it drags
                    RowLayout {
                        visible: page.inspecting
                        Layout.fillWidth: true; spacing: 10
                        Spinner { size: 16 }
                        Text {
                            Layout.fillWidth: true; elide: Text.ElideRight
                            text: (backend.inspectStage || "Starting yt-dlp") + "…"
                            color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.weight: Font.DemiBold
                        }
                        Text { text: page.waited + " s"; color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 } }
                    }
                    Callout {
                        visible: page.inspecting && page.waited >= 8
                        Layout.fillWidth: true
                        tone: "neutral"; iconName: "clock"
                        text: page.waited >= 25 ? "This site is answering slowly. You can keep waiting, or skip the preview: the download reads the link again anyway."
                            : "Video sites often take 5 to 15 seconds to answer, longer when they ask for a JavaScript check. You can skip the preview and start right away."
                        Btn { text: "Skip preview"; compact: true; onClicked: { page.skip = true; backend.clearRemote(); page.scrollTo(outputPanel) } }
                    }
                    RowLayout {
                        visible: page.inspecting
                        Layout.fillWidth: true; spacing: 18
                        Skeleton { Layout.preferredWidth: 256; Layout.preferredHeight: 144; radius: 8 }
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; spacing: 10
                            Skeleton { Layout.fillWidth: true; Layout.preferredHeight: 18 }
                            Skeleton { Layout.preferredWidth: 260; Layout.preferredHeight: 18 }
                            Skeleton { Layout.preferredWidth: 180; Layout.preferredHeight: 12; Layout.topMargin: 6 }
                            Row { spacing: 8; Layout.topMargin: 6; Skeleton { width: 90; height: 24; radius: 12 } Skeleton { width: 70; height: 24; radius: 12 } }
                        }
                    }
                    // failure, next to its step
                    Callout {
                        visible: page.failed && !page.inspecting
                        Layout.fillWidth: true
                        tone: "scarlet"; iconName: "alert"
                        heading: "The link could not be read"
                        text: backend.remoteError
                        Btn { text: "Try again"; iconName: "retry"; compact: true; onClicked: page.preview() }
                        Btn { text: "Skip preview"; compact: true; kind: "ghost"; onClicked: { page.skip = true; page.scrollTo(outputPanel) } }
                    }
                    RowLayout {
                        visible: page.skip && !page.previewed && !page.inspecting && !page.failed
                        Layout.fillWidth: true; spacing: 12
                        Icon { name: "info"; color: Theme.amber; size: 18 }
                        Txt { Layout.fillWidth: true; tone: 2; text: "Preview skipped. yt-dlp resolves the link when the download starts, so quality choices are not checked against the source." }
                        Btn { text: "Preview instead"; compact: true; onClicked: page.preview() }
                    }
                    // playlists from a file or share link: tick, and rename (the name is the folder, so keep it to update later)
                    ColumnLayout {
                        visible: page.fromFile
                        Layout.fillWidth: true; spacing: 6
                        Check {
                            visible: page.lists.length > 1
                            text: "All playlists"
                            checked: page.pickedLists.length === page.lists.length
                            onClicked: { var all = checked; page.lists = page.lists.map(function(l) { return Object.assign({}, l, { picked: all }) }) }
                        }
                        Repeater {
                            model: page.lists
                            delegate: RowLayout {
                                required property var modelData
                                required property int index
                                Layout.fillWidth: true; spacing: 12
                                Check { checked: modelData.picked; onClicked: page.setList(index, "picked", checked); Accessible.name: "Download " + modelData.name }
                                Field { text: modelData.name; Layout.fillWidth: true; Accessible.name: "Folder and album name"; onEditingFinished: if (text.trim().length) page.setList(index, "name", text.trim()) }
                                Tag { visible: modelData.search; iconName: "preview"; text: "Looked up on YouTube Music" }
                                Text {
                                    // what is already here, in the format chosen in Output
                                    readonly property var st: { backend.activeCount; return backend.playlistStatus(index, modelData.name, backend.folder, page.audio ? "Audio" : "Video", page.fmt, page.quality) }
                                    text: !st.compared ? "Not compared (searched songs)" : st.saved === 0 ? "Not downloaded yet"
                                        : st.new === 0 && st.removed === 0 ? "Up to date" : [st.new ? st.new + " new" : "", st.removed ? st.removed + " removed" : ""].filter(function(x) { return x }).join(" · ")
                                    color: !st.compared || st.saved === 0 ? Theme.ink3 : st.new === 0 && st.removed === 0 ? Theme.petrolHi : Theme.amber
                                    Layout.preferredWidth: 150; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight
                                    font.family: Theme.sans; font.pixelSize: Theme.tMeta
                                }
                                Text { text: modelData.count + (modelData.count === 1 ? " song" : " songs"); color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 } }
                            }
                        }
                        Txt {
                            visible: page.lists.some(function(l) { return l.search })
                            Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall
                            text: "This export only names the songs, so each one is searched on YouTube Music (about a second each); the match can be wrong."
                        }
                    }
                    // the preview itself
                    RowLayout {
                        visible: page.previewed && !page.inspecting
                        Layout.fillWidth: true; spacing: 20
                        Thumb {
                            Layout.preferredWidth: Math.min(288, inspectPanel.width * .36); Layout.preferredHeight: Layout.preferredWidth * 9 / 16
                            Layout.alignment: Qt.AlignTop
                            source: backend.preview.thumbnail || ""
                            fallback: backend.preview.playlist ? "playlist" : backend.preview.video === false ? "audio" : "video"
                            badge: backend.preview.playlist ? (backend.preview.count || 0) + " items" : (backend.preview.duration || "")
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; spacing: 8
                            Text {
                                Layout.fillWidth: true
                                text: backend.preview.title || ""
                                color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tLarge; font.weight: Font.DemiBold
                                wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight; lineHeight: 1.08
                            }
                            Txt {
                                Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall
                                text: [backend.preview.author, backend.preview.date].filter(function(x) { return !!x }).join("  ·  ")
                                visible: text.length > 0
                            }
                            Flow {
                                Layout.fillWidth: true; Layout.topMargin: 4; spacing: 8
                                Tag { visible: !!backend.preview.heights && backend.preview.heights.length > 0; tone: "petrol"; iconName: "video"; text: visible ? "Up to " + backend.preview.heights[0] + "p" : "" }
                                Tag { visible: backend.preview.video === false && !backend.preview.playlist; iconName: "audio"; text: "Audio only" }
                                Tag { visible: !!backend.preview.playlist; iconName: "playlist"; text: "Playlist · " + (backend.preview.count || 0) + " items" }
                                Tag { visible: !!backend.preview.size; text: "≈ " + (backend.preview.size || "") }
                                Tag { visible: !!backend.preview.site; iconName: "link"; text: backend.preview.site || "" }
                            }
                            Txt {
                                visible: !!backend.preview.playlist && !playlist.checked
                                Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall
                                text: "Turn on “Include the whole playlist” to queue every item."
                            }
                        }
                    }
                    // playlist contents
                    ColumnLayout {
                        visible: page.previewed && !!backend.preview.entries && backend.preview.entries.length > 0
                        Layout.fillWidth: true; spacing: 0
                        Repeater {
                            model: page.previewed && backend.preview.entries ? backend.preview.entries.slice(0, 6) : []
                            delegate: RowLayout {
                                required property var modelData
                                required property int index
                                Layout.fillWidth: true; Layout.preferredHeight: 34; spacing: 12
                                Text { text: String(index + 1).padStart(2, "0"); color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 }; Layout.preferredWidth: 22 }
                                Text { text: modelData.title; color: Theme.ink; elide: Text.ElideRight; Layout.fillWidth: true; font.family: Theme.sans; font.pixelSize: Theme.tSmall }
                                Text { text: modelData.duration; color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 } }
                            }
                        }
                        Txt {
                            visible: page.previewed && (backend.preview.count || 0) > 6
                            tone: 3; font.pixelSize: Theme.tSmall; Layout.topMargin: 4
                            text: "and " + ((backend.preview.count || 0) - 6) + " more"
                        }
                    }
                }

                DownloadAdjust {
                    id: adjust
                    Layout.fillWidth: true
                    unlocked: page.hasLinks && page.ready
                    audio: page.audio; fmt: page.fmt; playlist: playlist.checked
                    seconds: page.previewed && !backend.preview.playlist ? (backend.preview.seconds || 0) : 0
                }

                StationPanel {
                    id: outputPanel
                    Layout.fillWidth: true
                    title: "Output"; stop: page.stops[3]
                    open: page.hasLinks && page.ready
                    hint: "Unlocks after the preview, or when you skip it."
                    summary: "Choose what to keep and where."

                    Segmented {
                        Layout.preferredWidth: 280
                        options: [{ label: "Video", icon: "video" }, { label: "Audio only", icon: "audio" }]
                        current: page.audio ? 1 : 0
                        onPicked: function(i) { page.audio = i === 1; page.fmt = page.audio ? page.audioFormats[0].id : page.videoFormats[0].id; page.quality = "Best" }
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2; columnSpacing: 20; rowSpacing: 14
                        FieldLabel { text: "Format" }
                        Flow {
                            Layout.fillWidth: true; spacing: 8
                            Repeater {
                                model: page.audio ? page.audioFormats : page.videoFormats
                                delegate: Chip {
                                    required property var modelData
                                    text: modelData.id.toUpperCase(); note: modelData.note
                                    selected: page.fmt === modelData.id
                                    onClicked: { page.fmt = modelData.id; if (page.audio && ["webm", "wav", "flac"].indexOf(modelData.id) >= 0) page.quality = "Best" }
                                }
                            }
                        }
                        FieldLabel { text: page.audio ? "Bitrate" : "Resolution" }
                        Flow {
                            Layout.fillWidth: true; spacing: 8
                            Repeater {
                                model: page.audio ? page.audioQualities : page.videoQualities
                                delegate: Chip {
                                    required property string modelData
                                    text: modelData === "Best" ? "Best" : page.audio ? modelData : modelData
                                    note: modelData === "Best" ? (page.audio && page.fixedAudioQuality ? "as encoded" : page.audio && page.fmt === "m4a" ? "192 kbps" : "source max") : page.audio ? "kbps" : (page.heightNotes[modelData] || "")
                                    selected: page.quality === modelData
                                    onClicked: page.quality = modelData
                                }
                            }
                        }
                        FieldLabel { text: "In the file" }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 10
                            Toggle {
                                objectName: "extraMetadata"; Layout.fillWidth: true
                                text: "Write the title, artist and date"
                                note: page.fmt === "wav" ? "WAV keeps the title, artist and date, without chapters." : page.fmt === "flac" ? "FLAC keeps the tags, without chapters." : "Also the album, description and chapters, where the source has them. A part has no chapters."
                                checked: !!page.extras.metadata; onToggled: backend.setDownloadExtra("metadata", checked)
                            }
                            Toggle {
                                objectName: "extraCover"; Layout.fillWidth: true
                                text: "Add the cover picture"
                                enabled: page.coverFits
                                note: page.coverFits ? "Players and music apps show it as the artwork." : page.fmt.toUpperCase() + " has no room for a cover. Save it beside the file instead."
                                checked: !!page.extras.cover && page.coverFits; onToggled: backend.setDownloadExtra("cover", checked)
                            }
                        }
                        FieldLabel { text: "Beside it" }
                        Toggle {
                            objectName: "extraCoverFile"; Layout.fillWidth: true
                            text: "Save the cover as a JPG image"
                            note: "One image per downloaded file, named like it, in the same folder."
                            checked: !!page.extras.coverFile; onToggled: backend.setDownloadExtra("coverFile", checked)
                        }
                        FieldLabel { text: "Save to" }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8
                            PathField { path: backend.folder; iconName: "folder"; Layout.fillWidth: true; Accessible.description: "Output folder" }
                            Btn { text: "Change…"; onClicked: page.shell.chooseOutputFolder() }
                        }
                        Item { width: 1; height: 1 }
                        Toggle { id: dedupe; checked: backend.dedupeDefault; text: "Skip links already saved to this folder"; note: "Keeps a small archive file beside your downloads, per format."; Layout.fillWidth: true }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
                    RowLayout {
                        Layout.fillWidth: true; spacing: 16
                        Txt {
                            Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall
                            text: (page.audio ? "Audio as " : "Video as ") + page.fmt.toUpperCase() + (page.quality === "Best" ? ", best available" : page.audio ? ", " + page.quality + " kbps" : ", up to " + page.quality)
                                + " → " + page.folderName(backend.folder) + (page.fromFile ? "  ·  " + page.pickedLists.length + (page.pickedLists.length === 1 ? " playlist" : " playlists") : page.info.unique > 1 ? "  ·  " + page.info.unique + " links" : "")
                        }
                        Btn {
                            objectName: "downloadAction"
                            kind: page.queuedThis ? "secondary" : "primary"; iconName: page.queuedThis ? "retry" : "download"
                            implicitHeight: 44
                            text: page.queuedThis ? "Queue again" : page.fromFile ? (page.batchActive ? "Queue " : "Download ") + page.pickedLists.length + (page.pickedLists.length === 1 ? " playlist" : " playlists") : (page.info.unique > 1 ? "Download " + page.info.unique + " " : "Download ") + (page.audio ? (page.info.unique > 1 ? "audio files" : "audio") : page.info.unique > 1 ? "videos" : "video")
                            enabled: page.hasLinks && page.ready && backend.readyDownload && !backend.installing && adjust.valid
                            onClicked: page.start()
                        }
                    }
                }
            }
        }
    }
}
