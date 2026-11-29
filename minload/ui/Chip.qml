import QtQuick
import QtQuick.Controls
import "."

// Selectable option chip (formats, qualities, filters). Single-select groups set `selected` themselves.
AbstractButton {
    id: c
    property bool selected: false
    property string note: ""
    property string iconName: ""
    implicitHeight: note.length ? 46 : 32
    implicitWidth: Math.max(48, col.implicitWidth + 26)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.weight: Font.DemiBold
    Accessible.role: Accessible.RadioButton
    Accessible.checked: selected
    Accessible.name: text
    background: Rectangle {
        radius: Theme.radius
        color: c.selected ? Theme.petrolWash : c.hovered ? Theme.hover : Theme.raised
        border.width: 1
        border.color: c.selected ? Theme.petrol : c.hovered ? Theme.lineStrong : Theme.line
        opacity: c.enabled ? 1 : .45
        Behavior on color { ColorAnimation { duration: Theme.fast } }
        Behavior on border.color { ColorAnimation { duration: Theme.fast } }
        Rectangle { anchors.fill: parent; anchors.margins: -3; radius: Theme.radius + 3; color: "transparent"; border.width: 2; border.color: Theme.petrol; visible: c.visualFocus }
    }
    contentItem: Item {
        implicitWidth: col.implicitWidth; implicitHeight: col.implicitHeight
        Column {
            id: col
            anchors.centerIn: parent
            spacing: 1
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 6
                Icon { visible: c.iconName.length > 0; name: c.iconName; size: 15; color: c.selected ? Theme.petrolHi : Theme.ink2; anchors.verticalCenter: parent.verticalCenter }
                Text { text: c.text; font: c.font; color: !c.enabled ? Theme.ink3 : c.selected ? Theme.ink : Theme.ink2; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 1 }
            }
            Text {
                visible: c.note.length > 0
                anchors.horizontalCenter: parent.horizontalCenter
                text: c.note; font.family: Theme.sans; font.pixelSize: 11; color: c.selected ? Theme.ink2 : Theme.ink3
            }
        }
    }
}
