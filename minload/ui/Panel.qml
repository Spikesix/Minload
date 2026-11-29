import QtQuick
import QtQuick.Effects
import "."

// Raised enamel panel: top-lit gradient, hairline border, soft offset shadow, faint inner top highlight.
Item {
    id: p
    property alias radius: face.radius
    property bool lifted: true
    property color tint: "transparent"
    property color borderColor: Theme.line
    property real padding: 20
    default property alias content: body.data
    implicitHeight: body.childrenRect.height + padding * 2
    RectangularShadow {
        anchors.fill: face
        visible: p.lifted
        offset.y: 10; blur: 28; spread: -6
        radius: face.radius
        color: "#80000000"
    }
    Rectangle {
        id: face
        anchors.fill: parent
        radius: Theme.radiusPanel
        border.color: p.borderColor
        gradient: Gradient {
            GradientStop { position: 0; color: Theme.panelTop }
            GradientStop { position: 0.45; color: Theme.panel }
            GradientStop { position: 1; color: Theme.panel }
        }
        Behavior on border.color { ColorAnimation { duration: Theme.base } }
        Rectangle { anchors.fill: parent; radius: parent.radius; color: p.tint; visible: p.tint.a > 0 }
        Rectangle { x: parent.radius; width: parent.width - parent.radius * 2; height: 1; y: 1; color: "#0dffffff" }
    }
    Item {
        id: body
        x: p.padding; y: p.padding
        width: p.width - p.padding * 2
        height: childrenRect.height
    }
}
