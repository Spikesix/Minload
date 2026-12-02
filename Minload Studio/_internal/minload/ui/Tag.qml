import QtQuick
import "."

// Static information pill (resolution, size, source). Not interactive.
Rectangle {
    id: t
    property string text: ""
    property string iconName: ""
    property string tone: "neutral"   // neutral | petrol | amber | scarlet
    implicitHeight: 24
    implicitWidth: row.implicitWidth + 16
    radius: 12
    color: tone === "petrol" ? Theme.petrolWash : tone === "amber" ? Theme.amberWash : tone === "scarlet" ? Theme.scarletWash : Theme.raised
    border.color: tone === "petrol" ? Theme.petrolLine : tone === "amber" ? Theme.amberLine : tone === "scarlet" ? Theme.scarletLine : Theme.line
    readonly property color fg: tone === "petrol" ? Theme.petrolHi : tone === "amber" ? Theme.amber : tone === "scarlet" ? Theme.scarlet : Theme.ink2
    Row {
        id: row
        anchors.centerIn: parent; spacing: 5
        Icon { visible: t.iconName.length > 0; name: t.iconName; size: 13; color: t.fg; anchors.verticalCenter: parent.verticalCenter }
        Text { text: t.text; color: t.fg; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.weight: Font.DemiBold; font.features: { "tnum": 1 }; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 1 }
    }
}
