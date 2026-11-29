import QtQuick
import QtQuick.Controls
import "."

// One button vocabulary for the whole app: primary (line ink), secondary (raised), ghost, danger, icon-only.
AbstractButton {
    id: b
    property string kind: "secondary"   // primary | secondary | ghost | danger
    property string iconName: ""
    property bool trailingIcon: false
    property string tip: ""
    property bool compact: false
    property bool busy: false
    readonly property bool iconOnly: text.length === 0
    readonly property bool primary: kind === "primary"
    implicitHeight: compact ? 30 : Theme.control
    implicitWidth: iconOnly ? implicitHeight : Math.max(implicitHeight, row.implicitWidth + (compact ? 20 : 30))
    focusPolicy: Qt.StrongFocus
    hoverEnabled: true
    font.family: Theme.sans
    font.pixelSize: compact ? Theme.tSmall : Theme.tBody
    font.weight: Font.DemiBold
    Accessible.name: text.length ? text : tip
    Accessible.role: Accessible.Button

    readonly property color fg: !enabled ? Theme.ink3
        : primary ? Theme.inkOnPetrol
        : kind === "danger" ? Theme.scarlet
        : (hovered || activeFocus) ? Theme.ink : (kind === "ghost" ? Theme.ink2 : Theme.ink)

    background: Rectangle {
        radius: Theme.radius
        opacity: b.enabled ? 1 : (b.primary ? .42 : .6)
        border.width: b.kind === "ghost" ? 0 : 1
        border.color: b.primary ? Qt.lighter(Theme.petrol, b.down ? 1.0 : 1.18)
            : b.kind === "danger" && b.hovered ? Theme.scarletLine : (b.hovered ? Theme.lineStrong : Theme.line)
        gradient: Gradient {
            GradientStop { position: 0; color: b.primary ? (b.down ? Theme.petrol : b.hovered ? Theme.petrolHi : Qt.lighter(Theme.petrol, 1.07))
                : b.kind === "ghost" ? (b.down ? Theme.raised : b.hovered ? Theme.raised : "transparent")
                : b.kind === "danger" && b.hovered ? Theme.scarletWash
                : (b.down ? Theme.raised : b.hovered ? Theme.hover : Theme.raised) }
            GradientStop { position: 1; color: b.primary ? (b.down ? Qt.darker(Theme.petrol, 1.12) : Theme.petrol)
                : b.kind === "ghost" ? (b.down || b.hovered ? Theme.raised : "transparent")
                : b.kind === "danger" && b.hovered ? Theme.scarletWash
                : (b.down ? Theme.panel : b.hovered ? Theme.raised : Theme.panel) }
        }
        Behavior on border.color { ColorAnimation { duration: Theme.fast } }
        // keyboard focus ring sits outside the control so it never shifts layout
        Rectangle {
            anchors.fill: parent; anchors.margins: -3; radius: Theme.radius + 3
            color: "transparent"; border.width: 2; border.color: Theme.petrol
            visible: b.visualFocus
        }
    }
    contentItem: Item {
        implicitWidth: row.implicitWidth; implicitHeight: row.implicitHeight
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            layoutDirection: b.trailingIcon ? Qt.RightToLeft : Qt.LeftToRight
            scale: b.down ? .97 : 1
            Behavior on scale { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
            Spinner { visible: b.busy; size: b.compact ? 13 : 15; color: b.fg; anchors.verticalCenter: parent.verticalCenter }
            Icon { visible: b.iconName.length > 0 && !b.busy; name: b.iconName; color: b.fg; size: b.compact ? 15 : 17; anchors.verticalCenter: parent.verticalCenter }
            Text {
                visible: !b.iconOnly
                text: b.text; color: b.fg; font: b.font
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: 1
            }
        }
    }
    ToolTip.visible: tip.length > 0 && hovered
    ToolTip.delay: 450
    ToolTip.text: tip
}
