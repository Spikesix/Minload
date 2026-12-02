import QtQuick
import QtQuick.Effects
import "."

// Rounded media thumbnail. The artwork is the only colour on the panel; a drawn glyph stands in when there is none.
Item {
    id: th
    property url source: ""
    property string badge: ""
    property string fallback: "video"
    property real r: 8
    readonly property bool ready: img.status === Image.Ready
    Rectangle {
        anchors.fill: parent; radius: th.r
        gradient: Gradient {
            GradientStop { position: 0; color: "#14262c" }
            GradientStop { position: 1; color: Theme.inset }
        }
        border.color: Theme.line
        Icon { anchors.centerIn: parent; name: th.fallback; size: Math.min(36, parent.height * .34); color: Theme.ink3; visible: !th.ready }
    }
    Image {
        id: img
        anchors.fill: parent
        source: th.source
        fillMode: Image.PreserveAspectCrop
        asynchronous: true; cache: true
        sourceSize.width: Math.max(64, th.width * 2)
        visible: false
    }
    Item {
        id: mask
        anchors.fill: parent; visible: false
        layer.enabled: true; layer.smooth: true
        Rectangle { anchors.fill: parent; radius: th.r; color: "black" }
    }
    MultiEffect {
        anchors.fill: img
        source: img
        maskEnabled: true; maskSource: mask
        maskThresholdMin: 0.5; maskSpreadAtMin: 1.0
        visible: th.ready
        opacity: th.ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.slow } }
    }
    Rectangle { anchors.fill: parent; radius: th.r; color: "transparent"; border.color: "#16ffffff" }
    Rectangle {
        visible: th.badge.length > 0
        anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 7
        height: 20; width: badgeText.implicitWidth + 12; radius: 5
        color: "#e0050c0e"
        Text { id: badgeText; anchors.centerIn: parent; anchors.verticalCenterOffset: 1; text: th.badge; color: Theme.ink; font.family: Theme.sans; font.pixelSize: 11; font.weight: Font.Bold; font.features: { "tnum": 1 } }
    }
}
