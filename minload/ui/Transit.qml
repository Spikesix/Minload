import QtQuick
import QtQuick.Layouts
import "."

// The job on the line right now, shown where the user is looking: stage in words, a real progress bar, numbers.
Panel {
    id: t
    property var jobs: []
    readonly property var finals: ["Completed", "Failed", "Cancelled"]
    readonly property var current: {
        for (var i = 0; i < jobs.length; i++) if (finals.indexOf(jobs[i].status) < 0 && jobs[i].status !== "Queued") return jobs[i]
        for (var k = 0; k < jobs.length; k++) if (finals.indexOf(jobs[k].status) < 0) return jobs[k]
        return null
    }
    readonly property int position: current ? jobs.indexOf(current) + 1 : 0
    readonly property bool waiting: !!current && current.status === "Queued"
    readonly property bool unknown: !current || current.progress < 0
    readonly property real overall: {
        if (!jobs.length) return 0
        var s = 0
        for (var i = 0; i < jobs.length; i++) s += finals.indexOf(jobs[i].status) >= 0 || jobs[i].status === "Processing" ? 100 : Math.max(0, jobs[i].progress)
        return s / jobs.length
    }
    lifted: true
    borderColor: Theme.petrolLine
    padding: 20
    implicitHeight: col.implicitHeight + 40
    ColumnLayout {
        id: col
        width: parent.width; spacing: 10
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            Spinner { size: 18; visible: t.unknown && !t.waiting }
            Icon { visible: !t.unknown || t.waiting; name: t.current && t.current.kind === "Convert" ? "convert" : "download"; size: 18; color: Theme.petrolHi }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 2
                Text {
                    Layout.fillWidth: true; elide: Text.ElideRight
                    text: t.current ? t.current.title : ""
                    color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold
                }
                Text {
                    Layout.fillWidth: true; elide: Text.ElideRight
                    text: !t.current ? "" : t.waiting ? "Waiting for the job ahead to finish" : t.current.status === "Cancelling" ? "Stopping the engine…" : (t.current.stage || t.current.status) + (t.unknown ? "…" : "")
                    color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tSmall
                }
            }
            ColumnLayout {
                spacing: 0
                Text {
                    Layout.alignment: Qt.AlignRight
                    text: !t.current || t.unknown ? "" : Math.floor(t.current.progress) + "%"
                    color: Theme.ink; font.family: Theme.sans; font.pixelSize: 24; font.weight: Font.Bold; font.features: { "tnum": 1 }
                }
                Text {
                    Layout.alignment: Qt.AlignRight
                    visible: t.jobs.length > 1
                    text: "Job " + t.position + " of " + t.jobs.length
                    color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 }
                }
            }
            Btn { text: "Cancel"; kind: "ghost"; iconName: "stop"; enabled: !!t.current && t.current.status !== "Cancelling"; onClicked: backend.cancel(t.current.id) }
        }
        Bar {
            Layout.fillWidth: true; implicitHeight: 10
            value: !t.current || t.waiting ? 0 : t.unknown ? -1 : t.current.progress
            active: !!t.current && !t.waiting
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            Text {
                Layout.fillWidth: true; elide: Text.ElideRight
                text: !t.current ? "" : [t.current.size, t.current.speed].filter(function(x) { return !!x }).join("  ·  ")
                    || (!t.current || t.waiting ? "" : t.current.status === "Processing" ? "Almost done: the file is being put together on this computer."
                        : t.current.status === "Starting" ? "Sizes and speed appear as soon as the engine starts writing." : "")
                color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 }
            }
            Text {
                text: t.current && t.current.eta ? t.current.eta : ""
                color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.weight: Font.DemiBold; font.features: { "tnum": 1 }
            }
            Text {
                visible: t.jobs.length > 1
                text: "Batch " + Math.floor(t.overall) + "%"
                color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 }
            }
        }
    }
}
