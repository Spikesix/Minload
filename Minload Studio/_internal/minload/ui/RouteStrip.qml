import QtQuick
import QtQuick.Controls
import "."

// The signature: the job's route drawn as one disciplined line with stations.
// states[i]: "ahead" | "current" | "passed" | "working" | "failed" | "warn"
Item {
    id: route
    property var labels: ["Source", "Inspect", "Output", "Queue", "Saved"]
    property var details: []
    property var states: []
    property real train: -1          // progress 0..100 riding from the working station to the next one
    property int markerZone: 30
    signal stationClicked(int index)
    implicitHeight: 90

    readonly property int count: labels.length
    readonly property real inset: 12
    function px(i) { return inset + i * (width - inset * 2) / Math.max(1, count - 1) }
    readonly property int reach: {
        var r = 0
        for (var i = 0; i < count; i++) if (states[i] && states[i] !== "ahead") r = i
        return r
    }
    readonly property int workingIndex: states.indexOf("working")
    readonly property real litEnd: {
        var x = px(reach)
        if (workingIndex >= 0 && workingIndex < count - 1 && train > 0) x = px(workingIndex) + (px(workingIndex + 1) - px(workingIndex)) * Math.min(100, train) / 100
        return x
    }
    readonly property bool failed: states.indexOf("failed") >= 0

    // track
    Rectangle {
        id: track
        x: route.px(0); width: route.px(route.count - 1) - x
        y: 13; height: 6; radius: 3
        color: Theme.track
    }
    Rectangle {
        x: route.px(0); y: track.y; height: track.height; radius: 3
        width: Math.max(0, route.litEnd - x)
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Theme.petrolDeep }
            GradientStop { position: 1; color: Theme.petrol }
        }
        Behavior on width { NumberAnimation { duration: Theme.travel; easing.type: Easing.OutCubic } }
    }
    // only the leg into a failed or stopped station changes ink
    Repeater {
        model: route.count
        delegate: Rectangle {
            required property int index
            readonly property string s: route.states[index] || "ahead"
            visible: index > 0 && (s === "failed" || s === "warn")
            x: route.px(index - 1); width: route.px(index) - x
            y: track.y; height: track.height; radius: 3
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Theme.petrol }
                GradientStop { position: 1; color: s === "failed" ? Theme.scarlet : Theme.amber }
            }
        }
    }
    // the train: rides the lit edge while a job is underway
    Rectangle {
        visible: route.workingIndex >= 0 && route.workingIndex < route.count - 1
        width: 18; height: 10; radius: 5
        y: track.y - 2
        x: route.litEnd - width / 2
        color: Theme.ink
        border.color: Theme.petrolHi
        Behavior on x { NumberAnimation { duration: Theme.travel; easing.type: Easing.OutCubic } }
    }

    Repeater {
        model: route.count
        delegate: Item {
            id: st
            required property int index
            readonly property string state_: route.states[index] || "ahead"
            readonly property bool lit: state_ !== "ahead"
            readonly property bool here: state_ === "current" || state_ === "working"
            readonly property real cx: route.px(index)
            readonly property real slot: (route.width - route.inset * 2) / Math.max(1, route.count - 1)
            x: 0; y: 0; width: route.width; height: route.height

            onHereChanged: if (here && !Theme.reduce) pulse.restart()

            // the interchange halo: a soft petrol ring that stays on the current stop
            Rectangle {
                visible: st.here
                width: 34; height: 34; radius: 17
                x: st.cx - 17; y: track.y + track.height / 2 - 17
                color: "#2233b8c9"; border.width: 1; border.color: "#6633b8c9"
            }
            // arrival pulse: one expanding ring when the line reaches this stop
            Rectangle {
                id: ring
                width: 22; height: 22; radius: 11
                x: st.cx - 11; y: track.y + track.height / 2 - 11
                color: "transparent"; border.width: 2; border.color: Theme.petrol
                opacity: 0
                SequentialAnimation {
                    id: pulse
                    ParallelAnimation {
                        NumberAnimation { target: ring; property: "scale"; from: 1; to: 2.3; duration: 700; easing.type: Easing.OutCubic }
                        NumberAnimation { target: ring; property: "opacity"; from: .7; to: 0; duration: 700; easing.type: Easing.OutCubic }
                    }
                }
            }
            // marker
            Rectangle {
                id: marker
                readonly property real d: st.here ? 22 : (st.state_ === "failed" || st.state_ === "warn") ? 20 : 14
                width: d; height: d; radius: d / 2
                x: st.cx - d / 2; y: track.y + track.height / 2 - d / 2
                color: st.here ? Theme.ground : st.state_ === "passed" ? Theme.petrol : st.state_ === "failed" ? Theme.scarletWash : st.state_ === "warn" ? Theme.amberWash : Theme.ground
                border.width: st.here ? 4 : st.lit ? 2 : 2
                border.color: st.here ? Theme.ink : st.state_ === "passed" ? Theme.petrolHi : st.state_ === "failed" ? Theme.scarlet : st.state_ === "warn" ? Theme.amber : hit.containsMouse ? Theme.ink3 : Theme.lineStrong
                Behavior on width { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
                Behavior on color { ColorAnimation { duration: Theme.base } }
                Rectangle { visible: st.state_ === "working"; anchors.centerIn: parent; width: 6; height: 6; radius: 3; color: Theme.petrolHi }
                Icon { visible: st.state_ === "failed" || st.state_ === "warn"; anchors.centerIn: parent; name: st.state_ === "failed" ? "x" : "minus"; size: 12; stroke: 2.2; color: st.state_ === "failed" ? Theme.scarlet : Theme.amber }
            }
            // labels: first left-aligned, last right-aligned, the rest centred under their stop
            Column {
                id: labels
                spacing: 3
                y: track.y + 26
                width: Math.min(st.slot - 10, 200)
                x: st.index === 0 ? st.cx - 8 : st.index === route.count - 1 ? st.cx + 8 - width : st.cx - width / 2
                Caps {
                    width: parent.width
                    horizontalAlignment: st.index === 0 ? Text.AlignLeft : st.index === route.count - 1 ? Text.AlignRight : Text.AlignHCenter
                    text: route.labels[st.index]
                    color: st.here ? Theme.ink : st.state_ === "failed" ? Theme.scarlet : st.lit ? Theme.ink2 : hit.containsMouse ? Theme.ink2 : Theme.ink3
                }
                Text {
                    width: parent.width
                    horizontalAlignment: st.index === 0 ? Text.AlignLeft : st.index === route.count - 1 ? Text.AlignRight : Text.AlignHCenter
                    text: route.details[st.index] || ""
                    elide: Text.ElideRight
                    color: st.here ? Theme.ink2 : Theme.ink3
                    font.family: Theme.sans; font.pixelSize: Theme.tMeta
                    font.features: { "tnum": 1 }
                }
            }
            MouseArea {
                id: hit
                x: Math.min(marker.x, labels.x) - 4; y: 0
                width: Math.max(labels.width, marker.width) + 8; height: route.height
                hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: route.stationClicked(st.index)
                Accessible.role: Accessible.Button
                Accessible.name: route.labels[st.index] + ": " + (route.details[st.index] || st.state_)
            }
        }
    }
}
