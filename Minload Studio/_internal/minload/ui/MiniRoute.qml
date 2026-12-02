import QtQuick
import "."

// A job's own miniature of the route: queued, working, saved. The lit edge follows progress.
Item {
    id: m
    property string status: "Queued"
    property real progress: 0
    implicitHeight: 12
    readonly property bool done: status === "Completed"
    readonly property bool bad: status === "Failed"
    readonly property bool stopped: status === "Cancelled" || status === "Cancelling"
    readonly property bool working: !done && !bad && !stopped && status !== "Queued"
    readonly property real frac: done ? 1 : working ? (progress >= 0 ? .5 + progress / 200 : .5) : (bad || stopped) ? .5 : 0
    Rectangle { id: t; anchors.verticalCenter: parent.verticalCenter; x: 5; width: parent.width - 10; height: 3; radius: 1.5; color: Theme.track }
    Rectangle {
        anchors.verticalCenter: parent.verticalCenter; x: 5; height: 3; radius: 1.5
        width: t.width * m.frac
        color: m.bad ? Theme.scarlet : m.stopped ? Theme.amber : Theme.petrol
        Behavior on width { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
    }
    Repeater {
        model: 3
        delegate: Rectangle {
            required property int index
            readonly property bool reached: m.frac >= index / 2 - 0.001 && (index > 0 || true)
            readonly property bool isEnd: index === 2
            width: 10; height: 10; radius: 5
            anchors.verticalCenter: parent.verticalCenter
            x: 5 + t.width * index / 2 - 5
            color: reached && !(index === 1 && m.working) ? (index === 1 && (m.bad || m.stopped) ? (m.bad ? Theme.scarlet : Theme.amber) : Theme.petrol) : Theme.ground
            border.width: 2
            border.color: index === 1 && m.working ? Theme.ink : reached ? (index === 1 && m.bad ? Theme.scarlet : index === 1 && m.stopped ? Theme.amber : Theme.petrolHi) : Theme.lineStrong
        }
    }
}
