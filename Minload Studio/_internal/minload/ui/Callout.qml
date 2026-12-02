import QtQuick
import QtQuick.Layouts
import "."

// Inline message tied to its step. Tone carries meaning: amber attention, scarlet failure, petrol confirmation.
Rectangle {
    id: c
    property string tone: "amber"
    property string iconName: "info"
    property string heading: ""
    property string text: ""
    default property alias actions: actionRow.data
    implicitHeight: layout.implicitHeight + 28
    radius: Theme.radiusPanel
    color: tone === "scarlet" ? Theme.scarletWash : tone === "petrol" ? Theme.petrolWash : tone === "neutral" ? Theme.raised : Theme.amberWash
    border.color: tone === "scarlet" ? Theme.scarletLine : tone === "petrol" ? Theme.petrolLine : tone === "neutral" ? Theme.line : Theme.amberLine
    readonly property color ink: tone === "scarlet" ? Theme.scarlet : tone === "petrol" ? Theme.petrolHi : tone === "neutral" ? Theme.ink2 : Theme.amber
    RowLayout {
        id: layout
        x: 16; y: 14; width: parent.width - 32
        spacing: 14
        Icon { name: c.iconName; color: c.ink; size: 20; Layout.alignment: Qt.AlignTop; Layout.topMargin: 1 }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 3
            Text { visible: c.heading.length > 0; text: c.heading; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Text { visible: c.text.length > 0; text: c.text; color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tSmall; Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 6; elide: Text.ElideRight }
        }
        Row { id: actionRow; spacing: 8; Layout.alignment: Qt.AlignVCenter }
    }
}
