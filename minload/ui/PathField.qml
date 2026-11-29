import QtQuick
import QtQuick.Controls
import "."

// Read-only location: elides in the middle so both the drive and the final folder stay visible.
Rectangle {
    id: pf
    property string path: ""
    property string iconName: "folder"
    implicitHeight: Theme.control
    implicitWidth: 240
    radius: Theme.radius
    color: Theme.inset
    border.color: hov.hovered ? Theme.lineStrong : Theme.line
    Accessible.role: Accessible.StaticText
    Accessible.name: path
    HoverHandler { id: hov }
    Icon { id: ic; name: pf.iconName; size: 16; color: Theme.ink3; x: 12; anchors.verticalCenter: parent.verticalCenter }
    Text {
        id: label
        anchors.left: ic.right; anchors.leftMargin: 10; anchors.right: parent.right; anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 1
        text: pf.path
        elide: Text.ElideMiddle
        color: Theme.ink
        font.family: Theme.mono; font.pixelSize: 12
    }
    ToolTip.visible: hov.hovered && label.truncated
    ToolTip.text: pf.path
    ToolTip.delay: 400
}
