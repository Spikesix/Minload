import QtQuick
import QtQuick.Layouts
import "."

// A stop on the route rendered as a working panel. Ahead stops collapse to one quiet row naming what unlocks them.
Panel {
    id: sp
    property string title: ""
    property string hint: ""
    property string summary: ""
    property string stop: "ahead"   // ahead | current | passed | failed | warn
    property bool open: stop !== "ahead"
    default property alias stationContent: inner.data
    property alias trailing: trail.data
    lifted: stop === "current"
    borderColor: stop === "current" ? Theme.petrolLine : stop === "failed" ? Theme.scarletLine : Theme.line
    padding: 0
    implicitHeight: head.height + (open ? inner.implicitHeight + 40 : 0)

    Item {
        id: head
        width: sp.width; height: 58
        Rectangle {
            id: dot
            x: 22 - width / 2; anchors.verticalCenter: parent.verticalCenter
            width: sp.stop === "current" ? 16 : 12; height: width; radius: width / 2
            color: sp.stop === "passed" ? Theme.petrol : sp.stop === "failed" ? Theme.scarletWash : sp.stop === "warn" ? Theme.amberWash : Theme.ground
            border.width: sp.stop === "current" ? 3 : 2
            border.color: sp.stop === "current" ? Theme.ink : sp.stop === "passed" ? Theme.petrolHi : sp.stop === "failed" ? Theme.scarlet : sp.stop === "warn" ? Theme.amber : Theme.lineStrong
            Behavior on width { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
            Behavior on color { ColorAnimation { duration: Theme.base } }
        }
        RowLayout {
            x: 42; width: parent.width - 42 - 16
            anchors.verticalCenter: parent.verticalCenter
            spacing: 12
            Text {
                text: sp.title
                color: sp.stop === "ahead" ? Theme.ink2 : Theme.ink
                font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold
            }
            Text {
                Layout.fillWidth: true
                text: sp.open ? sp.summary : sp.hint
                color: Theme.ink3; elide: Text.ElideRight
                font.family: Theme.sans; font.pixelSize: Theme.tSmall
            }
            Row { id: trail; spacing: 8; Layout.alignment: Qt.AlignVCenter }
        }
    }
    Rectangle { visible: sp.open; y: head.height; x: 20; width: sp.width - 40; height: 1; color: Theme.line }
    ColumnLayout {
        id: inner
        visible: sp.open
        opacity: sp.open ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
        x: 20; y: head.height + 20; width: sp.width - 40
        spacing: 14
    }
}
