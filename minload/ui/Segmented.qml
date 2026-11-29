import QtQuick
import QtQuick.Controls
import "."

// Two to four mutually exclusive options on one track; the thumb slides to the chosen one.
Rectangle {
    id: seg
    property var options: []          // [{label, icon}]
    property int current: 0
    property var disabled: []
    signal picked(int index)
    implicitHeight: Theme.control
    implicitWidth: 240
    radius: Theme.radius
    color: Theme.inset
    border.color: Theme.line
    Accessible.role: Accessible.PageTabList
    Rectangle {
        id: thumb
        y: 3; height: parent.height - 6
        width: (seg.width - 6) / Math.max(1, seg.options.length)
        x: 3 + seg.current * width
        radius: Theme.radius - 2
        border.color: Theme.petrolLine
        gradient: Gradient {
            GradientStop { position: 0; color: "#1b3940" }
            GradientStop { position: 1; color: Theme.petrolWash }
        }
        Behavior on x { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
    }
    Row {
        anchors.fill: parent; anchors.margins: 3
        Repeater {
            model: seg.options
            delegate: AbstractButton {
                id: opt
                required property var modelData
                required property int index
                width: (seg.width - 6) / Math.max(1, seg.options.length); height: parent.height
                hoverEnabled: true; focusPolicy: Qt.StrongFocus
                enabled: seg.enabled && seg.disabled.indexOf(index) < 0
                Accessible.role: Accessible.PageTab; Accessible.name: modelData.label; Accessible.selected: seg.current === index
                onClicked: { seg.current = index; seg.picked(index) }
                Keys.onLeftPressed: if (seg.current > 0) { seg.current--; seg.picked(seg.current) }
                Keys.onRightPressed: if (seg.current < seg.options.length - 1 && seg.disabled.indexOf(seg.current + 1) < 0) { seg.current++; seg.picked(seg.current) }
                background: Rectangle { color: "transparent"; radius: Theme.radius - 2; border.width: opt.visualFocus ? 2 : 0; border.color: Theme.petrol }
                contentItem: Item {
                    Row {
                        anchors.centerIn: parent; spacing: 7
                        Icon { visible: !!opt.modelData.icon; name: opt.modelData.icon || "file"; size: 16; color: !opt.enabled ? Theme.ink3 : seg.current === opt.index ? Theme.petrolHi : opt.hovered ? Theme.ink : Theme.ink2; anchors.verticalCenter: parent.verticalCenter }
                        Text { text: opt.modelData.label; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.weight: Font.DemiBold; color: !opt.enabled ? Theme.ink3 : seg.current === opt.index ? Theme.ink : opt.hovered ? Theme.ink : Theme.ink2; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 1 }
                    }
                }
            }
        }
    }
}
