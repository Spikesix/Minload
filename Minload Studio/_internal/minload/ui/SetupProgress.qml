import QtQuick
import QtQuick.Layouts
import "."

// Per-engine install progress: what is happening now, a real bar while bytes arrive, and where the files ended up.
ColumnLayout {
    id: sp
    property var steps: backend.setupSteps
    readonly property var order: ["yt-dlp", "ffmpeg", "deno"]
    readonly property var names: ({ "yt-dlp": "yt-dlp", "ffmpeg": "FFmpeg + FFprobe", "deno": "Deno" })
    readonly property var keys: order.filter(function(k) { return !!steps[k] })
    spacing: 0

    function line(s) {
        if (!s) return ""
        if (s.state === "queued") return "Waiting for its turn"
        if (s.state === "checking") return "Finding the latest official release on GitHub…"
        if (s.state === "downloading") return s.total > 0 ? "Downloading  " + s.done.toFixed(0) + " of " + s.total.toFixed(0) + " MB" : s.done > 0 ? "Downloading  " + s.done.toFixed(0) + " MB" : "Starting the download…"
        if (s.state === "unpacking") return "Fingerprint matches the official release. Unpacking…"
        if (s.state === "verifying") return "Testing that it runs on this computer…"
        if (s.state === "done") return "Installed"
        if (s.state === "failed") return "Not installed"
        return ""
    }

    Repeater {
        model: sp.keys
        delegate: ColumnLayout {
            id: row
            required property string modelData
            required property int index
            readonly property var s: sp.steps[modelData] || ({})
            readonly property bool busy: ["checking", "downloading", "unpacking", "verifying"].indexOf(s.state) >= 0
            Layout.fillWidth: true; spacing: 8
            Rectangle { visible: row.index > 0; Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line; opacity: .7; Layout.bottomMargin: 6 }
            RowLayout {
                Layout.fillWidth: true; spacing: 12
                Item {
                    Layout.preferredWidth: 20; Layout.preferredHeight: 20; Layout.alignment: Qt.AlignTop
                    Spinner { anchors.centerIn: parent; size: 18; visible: row.busy }
                    Icon { anchors.centerIn: parent; visible: !row.busy; size: 18
                        name: row.s.state === "done" ? "check" : row.s.state === "failed" ? "alert" : "clock"
                        color: row.s.state === "done" ? Theme.petrolHi : row.s.state === "failed" ? Theme.scarlet : Theme.ink3 }
                }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 3
                    RowLayout {
                        Layout.fillWidth: true; spacing: 10
                        Text { text: sp.names[row.modelData]; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold }
                        Text {
                            Layout.fillWidth: true; elide: Text.ElideRight
                            text: sp.line(row.s)
                            color: row.s.state === "failed" ? Theme.scarlet : row.s.state === "done" ? Theme.petrolHi : Theme.ink2
                            font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.features: { "tnum": 1 }
                        }
                        Text {
                            visible: row.s.state === "downloading" && row.s.total > 0
                            text: Math.floor(row.s.done * 100 / Math.max(1, row.s.total)) + "%"
                            color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.weight: Font.DemiBold; font.features: { "tnum": 1 }
                        }
                    }
                    Bar {
                        Layout.fillWidth: true; Layout.topMargin: 4; Layout.bottomMargin: 2
                        visible: row.busy || row.s.state === "queued"
                        implicitHeight: 6
                        value: row.s.state === "queued" ? 0 : row.s.state === "downloading" && row.s.total > 0 ? row.s.done * 100 / row.s.total : -1
                        active: row.busy
                    }
                    Text {
                        visible: (row.s.state === "done" || row.s.state === "failed") && !!row.s.detail
                        Layout.fillWidth: true
                        text: row.s.detail || ""
                        wrapMode: row.s.state === "failed" ? Text.WordWrap : Text.NoWrap
                        elide: row.s.state === "failed" ? Text.ElideNone : Text.ElideMiddle
                        color: row.s.state === "failed" ? Theme.ink2 : Theme.ink3
                        font.family: row.s.state === "failed" ? Theme.sans : Theme.mono; font.pixelSize: row.s.state === "failed" ? Theme.tSmall : 12
                    }
                }
            }
            Item { Layout.preferredHeight: 6 }
        }
    }
}
