import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// The queue column: every job riding its own miniature of the route.
Rectangle {
    id: panel
    property bool drawer: false
    signal closeRequested()
    signal showLogs(string id)
    color: Theme.rail
    Rectangle { width: 1; height: parent.height; color: Theme.line }

    ColumnLayout {
        anchors.fill: parent; anchors.leftMargin: 1
        spacing: 0
        Item {
            Layout.fillWidth: true; Layout.preferredHeight: 64
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 18; anchors.rightMargin: 12; spacing: 10
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 1
                    Text { text: "Activity"; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold }
                    Text {
                        text: backend.activeCount ? backend.activeCount + (backend.activeCount === 1 ? " job on the line" : " jobs on the line") : backend.jobCount ? "All jobs have arrived" : "One job runs at a time"
                        color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta
                    }
                }
                Btn { compact: true; kind: "ghost"; iconName: "x"; tip: panel.drawer ? "Close (Esc)" : "Hide Activity (Ctrl+J)"; onClicked: panel.closeRequested() }
            }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
        ListView {
            id: jobs
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.margins: 12
            clip: true; spacing: 10
            model: backend.jobModel
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: Scroller {}
            delegate: JobCard { onShowLogs: function(id) { panel.showLogs(id) } }
            add: Transition { enabled: !Theme.reduce; NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.base } NumberAnimation { property: "y"; from: -12; duration: Theme.base; easing.type: Easing.OutCubic } }
            displaced: Transition { enabled: !Theme.reduce; NumberAnimation { property: "y"; duration: Theme.base; easing.type: Easing.OutCubic } }

            ColumnLayout {
                anchors.centerIn: parent
                width: parent.width - 36
                visible: jobs.count === 0
                spacing: 10
                Item {
                    Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: 120; Layout.preferredHeight: 24
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; x: 5; width: parent.width - 10; height: 3; radius: 1.5; color: Theme.track }
                    Repeater { model: 3; delegate: Rectangle { required property int index; width: 10; height: 10; radius: 5; anchors.verticalCenter: parent.verticalCenter; x: index * 55; color: Theme.ground; border.width: 2; border.color: Theme.lineStrong } }
                }
                Text { text: "Nothing on the line"; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold; Layout.alignment: Qt.AlignHCenter }
                Txt { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; tone: 3; font.pixelSize: Theme.tSmall; text: "Downloads and conversions appear here with live progress, speed and time left." }
            }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 12; spacing: 8
            Text { Layout.fillWidth: true; text: backend.jobCount ? backend.jobCount + " in this session" : ""; color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.features: { "tnum": 1 } }
            Btn { text: "Clear finished"; compact: true; enabled: backend.jobCount > backend.activeCount; onClicked: backend.clearFinished() }
        }
    }
}
