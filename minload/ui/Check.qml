import QtQuick
import QtQuick.Controls
import "."

CheckBox {
    id: c
    hoverEnabled: true
    padding: 0
    spacing: 10
    font.family: Theme.sans; font.pixelSize: Theme.tBody
    implicitWidth: text.length ? implicitContentWidth : indicator.implicitWidth
    implicitHeight: Math.max(indicator.implicitHeight, text.length ? implicitContentHeight : 0)
    indicator: Rectangle {
        implicitWidth: 20; implicitHeight: 20; radius: 5
        x: c.leftPadding; anchors.verticalCenter: parent.verticalCenter
        color: c.checked ? Theme.petrol : Theme.inset
        border.color: c.checked ? Theme.petrolHi : c.hovered ? Theme.lineStrong : Theme.line
        opacity: c.enabled ? 1 : .45
        Behavior on color { ColorAnimation { duration: Theme.fast } }
        Icon { anchors.centerIn: parent; name: "check"; size: 15; stroke: 2.2; color: Theme.inkOnPetrol; visible: c.checked }
        Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 8; color: "transparent"; border.width: 2; border.color: Theme.petrol; visible: c.visualFocus }
    }
    contentItem: Text {
        leftPadding: c.text.length ? c.indicator.width + c.spacing : 0
        text: c.text; font: c.font; color: c.enabled ? Theme.ink : Theme.ink3
        verticalAlignment: Text.AlignVCenter
    }
}
