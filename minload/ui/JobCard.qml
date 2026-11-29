import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// One job in transit. Cancelled and failed jobs stay on the board, marked, until cleared.
Rectangle {
    id: card
    required property var job
    signal showLogs(string id)
    readonly property string st: job.status
    readonly property bool finalState: st === "Completed" || st === "Failed" || st === "Cancelled"
    readonly property bool running: !finalState && st !== "Queued" && st !== "Cancelling"
    // how many jobs ride before this one (the active one included)
    readonly property int ahead: {
        if (st !== "Queued") return 0
        var n = 0, list = backend.jobs
        for (var i = 0; i < list.length; i++) {
            if (list[i].id === job.id) break
            if (["Completed", "Failed", "Cancelled"].indexOf(list[i].status) < 0) n++
        }
        return n
    }
    width: ListView.view ? ListView.view.width : 300
    implicitHeight: col.implicitHeight + 26
    radius: Theme.radiusPanel
    color: st === "Failed" ? Theme.scarletWash : running ? Theme.raised : Theme.panel
    border.color: st === "Failed" ? Theme.scarletLine : running ? Theme.petrolLine : Theme.line
    Behavior on color { ColorAnimation { duration: Theme.base } }
    Behavior on border.color { ColorAnimation { duration: Theme.base } }

    ColumnLayout {
        id: col
        x: 14; y: 13; width: parent.width - 28
        spacing: 8
        RowLayout {
            Layout.fillWidth: true; spacing: 9
            Rectangle {
                Layout.preferredWidth: 28; Layout.preferredHeight: 28; radius: 7
                color: Theme.inset; border.color: Theme.line
                Icon { anchors.centerIn: parent; name: card.job.kind === "Convert" ? "convert" : "download"; size: 15; color: card.running ? Theme.petrolHi : Theme.ink2 }
            }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 1
                Text {
                    Layout.fillWidth: true
                    text: card.job.title; elide: Text.ElideRight; maximumLineCount: 1
                    color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.weight: Font.DemiBold
                    HoverHandler { id: titleHover }
                    ToolTip.visible: titleHover.hovered && truncated; ToolTip.text: card.job.title; ToolTip.delay: 500
                }
                Text {
                    Layout.fillWidth: true
                    text: [card.job.kind, card.job.profile].filter(function(x){ return !!x }).join(" · ")
                    color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; elide: Text.ElideRight
                }
            }
            Text {
                text: card.st === "Completed" ? "Saved" : card.st
                color: Theme.statusColor(card.st); font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.weight: Font.Bold
                Layout.alignment: Qt.AlignTop
            }
        }
        // what the engine is doing right now, in words
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            visible: !card.finalState
            Spinner { size: 13; visible: card.running && card.job.progress < 0 || card.st === "Cancelling"; color: card.st === "Cancelling" ? Theme.amber : Theme.petrolHi }
            Text {
                Layout.fillWidth: true; elide: Text.ElideRight
                text: card.st === "Queued" ? (card.ahead === 0 ? "Next on the line" : card.ahead === 1 ? "Waiting: 1 job ahead" : "Waiting: " + card.ahead + " jobs ahead")
                    : card.st === "Cancelling" ? "Stopping the engine…" : (card.job.stage || card.st) + (card.job.progress < 0 ? "…" : "")
                color: card.st === "Queued" ? Theme.ink3 : Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tMeta
            }
            Text {
                visible: card.running && card.job.progress >= 0
                text: Math.floor(card.job.progress) + "%"
                color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.weight: Font.Bold; font.features: { "tnum": 1 }
            }
        }
        Bar {
            Layout.fillWidth: true; implicitHeight: 8
            visible: !card.finalState
            value: card.st === "Queued" ? 0 : card.job.progress
            active: card.running
            ink: card.st === "Cancelling" ? Theme.amber : Theme.petrol
        }
        Text {
            Layout.fillWidth: true; elide: Text.ElideLeft
            visible: card.running && text.length > 0
            text: [card.job.size, card.job.speed, card.job.eta].filter(function(x){ return !!x }).join("  ·  ")
            color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 }
        }
        Text {
            Layout.fillWidth: true
            visible: card.finalState && !!card.job.detail
            text: card.job.detail
            color: card.st === "Failed" ? Theme.scarlet : Theme.ink2
            font.family: Theme.sans; font.pixelSize: Theme.tMeta
            wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Btn { compact: true; kind: "primary"; text: "Open"; iconName: "open"; visible: !!card.job.output && card.st === "Completed"; onClicked: backend.openOutput(card.job.output) }
            Btn { compact: true; iconName: "reveal"; tip: "Show in folder"; visible: !!card.job.output; onClicked: backend.revealOutput(card.job.output) }
            Btn { compact: true; text: "Retry"; iconName: "retry"; visible: card.st === "Failed" || card.st === "Cancelled"; enabled: !backend.installing; onClicked: backend.retry(card.job.id) }
            Btn { compact: true; iconName: "logs"; tip: "Engine log"; kind: "ghost"; onClicked: card.showLogs(card.job.id) }
            Item { Layout.fillWidth: true }
            Btn { compact: true; text: "Cancel"; kind: "ghost"; iconName: "stop"; visible: !card.finalState && card.st !== "Cancelling"; onClicked: backend.cancel(card.job.id) }
        }
    }
}
