import QtQuick
import "."

// A real progress bar. value 0..100 fills it; value < 0 means "working, amount unknown" and a segment travels the track.
// While active, a soft sheen moves across the filled part so progress never looks frozen between engine updates.
Rectangle {
    id: bar
    property real value: 0
    property color ink: Theme.petrol
    property bool active: true
    implicitHeight: 4
    radius: height / 2
    color: Theme.track
    clip: true
    readonly property bool unknown: value < 0
    Rectangle {
        id: fill
        visible: !bar.unknown
        height: parent.height; radius: parent.radius
        width: Math.max(bar.value > 0 ? height : 0, parent.width * Math.max(0, Math.min(100, bar.value)) / 100)
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.darker(bar.ink, 1.35) }
            GradientStop { position: 1; color: bar.ink }
        }
        Behavior on width { NumberAnimation { duration: Theme.reduce ? 0 : 280; easing.type: Easing.OutCubic } }
        Rectangle {
            id: sheen
            visible: bar.active && !Theme.reduce && fill.width > 24
            width: 60; height: parent.height
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#00ffffff" }
                GradientStop { position: .5; color: "#40ffffff" }
                GradientStop { position: 1; color: "#00ffffff" }
            }
            XAnimator on x { running: sheen.visible; from: -60; to: Math.max(60, fill.width); duration: 1500; loops: Animation.Infinite }
        }
    }
    Rectangle {
        id: runner
        visible: bar.unknown
        height: parent.height; radius: parent.radius
        width: Math.max(40, parent.width * .3)
        color: bar.ink
        opacity: Theme.reduce ? .55 : 1
        x: Theme.reduce ? (parent.width - width) / 2 : 0
        XAnimator on x {
            running: runner.visible && !Theme.reduce
            from: -runner.width; to: bar.width
            duration: 1200; loops: Animation.Infinite; easing.type: Easing.InOutQuad
        }
    }
}
