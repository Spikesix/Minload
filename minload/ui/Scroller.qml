import QtQuick
import QtQuick.Controls
import "."

ScrollBar {
    id: sb
    policy: ScrollBar.AsNeeded
    implicitWidth: 12
    padding: 3
    contentItem: Rectangle {
        implicitWidth: 6; radius: 3
        color: sb.pressed ? Theme.ink3 : sb.hovered ? Theme.lineStrong : Theme.line
        opacity: sb.active || sb.hovered ? 1 : .55
        Behavior on opacity { NumberAnimation { duration: Theme.base } }
    }
    background: null
}
