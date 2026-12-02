import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// One answer to "where should Minload get this engine?": a radio row that says what it does in plain words.
AbstractButton {
    id: o
    property string iconName: "portable"
    property string heading: ""
    property string detail: ""
    property string path: ""
    property string badge: ""
    property bool selected: false
    property bool quiet: false            // a "not now" answer: drawn lighter
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.role: Accessible.RadioButton
    Accessible.name: heading
    Accessible.description: detail
    Accessible.checked: selected
    implicitHeight: body.implicitHeight + 24
    implicitWidth: 320
    Keys.onSpacePressed: clicked()

    background: Rectangle {
        radius: Theme.radius + 2
        color: o.selected ? Theme.petrolWash : o.hovered ? Theme.raised : Theme.inset
        border.color: o.selected ? Theme.petrolLine : o.hovered ? Theme.lineStrong : Theme.line
        Behavior on color { ColorAnimation { duration: Theme.fast } }
        Behavior on border.color { ColorAnimation { duration: Theme.fast } }
        Rectangle { anchors.fill: parent; anchors.margins: -3; radius: parent.radius + 3; color: "transparent"; border.width: 2; border.color: Theme.petrol; visible: o.visualFocus }
    }
    contentItem: Item {
        RowLayout {
            id: body
            x: 14; y: 12; width: parent.width - 28
            spacing: 12
            // radio mark
            Rectangle {
                Layout.alignment: Qt.AlignTop; Layout.topMargin: 1
                implicitWidth: 18; implicitHeight: 18; radius: 9
                color: Theme.ground
                border.width: o.selected ? 2 : 1.5
                border.color: o.selected ? Theme.petrolHi : o.hovered ? Theme.ink3 : Theme.lineStrong
                Rectangle { anchors.centerIn: parent; width: 8; height: 8; radius: 4; color: Theme.petrolHi; scale: o.selected ? 1 : 0; Behavior on scale { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutBack } } }
            }
            Icon { Layout.alignment: Qt.AlignTop; name: o.iconName; size: 18; color: o.selected ? Theme.petrolHi : o.quiet ? Theme.ink3 : Theme.ink2 }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 4
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    Text { text: o.heading; color: o.quiet && !o.selected ? Theme.ink2 : Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold; Layout.fillWidth: !o.badge.length; wrapMode: Text.WordWrap }
                    Tag { visible: o.badge.length > 0; text: o.badge; tone: "petrol"; implicitHeight: 20 }
                    Item { Layout.fillWidth: true; visible: o.badge.length > 0 }
                }
                Text {
                    visible: o.path.length > 0
                    Layout.fillWidth: true
                    text: o.path; elide: Text.ElideMiddle
                    color: o.selected ? Theme.ink : Theme.ink2; font.family: Theme.mono; font.pixelSize: 12
                }
                Text {
                    visible: o.detail.length > 0
                    Layout.fillWidth: true
                    text: o.detail; wrapMode: Text.WordWrap
                    color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tSmall; lineHeight: 1.1
                }
            }
        }
    }
}
