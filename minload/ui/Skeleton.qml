import QtQuick
import "."

// Loading placeholder with a slow sheen; static when the system asks for less motion.
Rectangle {
    id: sk
    radius: 5
    color: Theme.raised
    clip: true
    Rectangle {
        id: sheen
        width: sk.width * .6; height: sk.height
        visible: !Theme.reduce
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#00ffffff" }
            GradientStop { position: .5; color: "#0fffffff" }
            GradientStop { position: 1; color: "#00ffffff" }
        }
        NumberAnimation on x { running: sk.visible && !Theme.reduce; from: -sheen.width; to: sk.width; duration: 1400; loops: Animation.Infinite; easing.type: Easing.InOutSine }
    }
}
