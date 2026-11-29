import QtQuick
import QtQuick.Controls
import "."

// Switch with a label and optional explanation underneath.
Switch {
    id: s
    property string note: ""
    hoverEnabled: true
    font.family: Theme.sans; font.pixelSize: Theme.tBody
    spacing: 12
    padding: 0
    indicator: Rectangle {
        x: s.leftPadding; y: s.topPadding + 2
        implicitWidth: 38; implicitHeight: 22; radius: 11
        color: s.checked ? Theme.petrolDeep : Theme.inset
        border.color: s.checked ? Theme.petrol : s.hovered ? Theme.lineStrong : Theme.line
        opacity: s.enabled ? 1 : .5
        Behavior on color { ColorAnimation { duration: Theme.fast } }
        Rectangle {
            width: 16; height: 16; radius: 8; y: 3
            x: s.checked ? parent.width - width - 3 : 3
            color: s.checked ? Theme.ink : Theme.ink2
            Behavior on x { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
        }
        Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 14; color: "transparent"; border.width: 2; border.color: Theme.petrol; visible: s.visualFocus }
    }
    contentItem: Column {
        leftPadding: s.indicator.width + s.spacing
        spacing: 2
        Text { text: s.text; color: s.enabled ? Theme.ink : Theme.ink3; font: s.font; topPadding: 3 }
        Text { visible: s.note.length > 0; text: s.note; color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tSmall; width: Math.max(0, s.availableWidth - s.indicator.width - s.spacing); wrapMode: Text.WordWrap }
    }
}
