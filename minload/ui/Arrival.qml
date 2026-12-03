import QtQuick
import QtQuick.Layouts
import "."

// The end of the line: what arrived, where, and what to do next.
Panel {
    id: a
    property int total: 0
    property int saved: 0
    property int cancelled: 0
    signal again()
    readonly property bool stopped: saved === 0 && cancelled === total && total > 0
    property string output: ""
    property string folder: ""
    property string againText: "New download"
    signal another()
    signal showActivity()
    readonly property bool allGood: saved === total && total > 0
    readonly property bool partial: saved === 0 && !stopped && output.length > 0
    readonly property bool noneSaved: saved === 0 && !stopped && !partial
    borderColor: stopped ? Theme.amberLine : noneSaved ? Theme.scarletLine : allGood ? Theme.petrolLine : Theme.amberLine
    tint: stopped ? "#10e8b65a" : noneSaved ? "#1af07468" : allGood ? "#1433b8c9" : "#14e8b65a"
    padding: 18
    implicitHeight: row.implicitHeight + 36
    function base(p) { var parts = String(p).split(/[\\/]/).filter(function(x) { return x.length }); return parts.length ? parts[parts.length - 1] : p }
    RowLayout {
        id: row
        width: parent.width; spacing: 16
        Rectangle {
            Layout.preferredWidth: 40; Layout.preferredHeight: 40; radius: 20
            color: a.stopped ? Theme.amberWash : a.noneSaved ? Theme.scarletWash : Theme.ground
            border.width: 4; border.color: a.stopped ? Theme.amber : a.noneSaved ? Theme.scarlet : Theme.ink
            Icon { anchors.centerIn: parent; name: a.stopped ? "stop" : a.noneSaved ? "x" : a.allGood ? "check" : "alert"; size: 18; stroke: 2.2; color: a.stopped ? Theme.amber : a.noneSaved ? Theme.scarlet : a.allGood ? Theme.petrolHi : Theme.amber }
        }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 3
            Text {
                Layout.fillWidth: true
                text: a.stopped ? (a.output ? "Stopped. What arrived before the stop is saved" : a.total === 1 ? "Cancelled before it arrived" : "All " + a.total + " jobs were cancelled")
                    : a.noneSaved ? (a.total === 1 ? "That job did not arrive" : "None of the " + a.total + " jobs arrived")
                    : a.allGood ? (a.total === 1 ? "Saved to " + a.base(a.folder) : a.total + " files saved to " + a.base(a.folder))
                    : a.partial ? "Some files were saved. See Activity for details"
                    : a.saved + " of " + a.total + " saved to " + a.base(a.folder)
                color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tTitle; font.weight: Font.DemiBold; elide: Text.ElideRight
            }
            Text {
                Layout.fillWidth: true
                text: a.output ? a.base(a.output) : a.stopped ? "Nothing was saved and no partial files were left behind." : a.noneSaved ? "The reason is on the job in Activity, with the full engine log." : "Nothing new was written; the files may already be in that folder."
                color: Theme.ink2; font.family: a.output ? Theme.mono : Theme.sans; font.pixelSize: a.output ? 12 : Theme.tSmall
                elide: a.output ? Text.ElideMiddle : Text.ElideNone; wrapMode: a.output ? Text.NoWrap : Text.WordWrap
            }
        }
        Btn { visible: !!a.output; kind: "primary"; text: "Open"; iconName: "open"; onClicked: backend.openOutput(a.output) }
        Btn { visible: !!a.output; iconName: "reveal"; tip: "Show in folder"; onClicked: backend.revealOutput(a.output) }
        Btn { visible: a.stopped; kind: "primary"; text: "Start again"; iconName: "retry"; onClicked: a.again() }
        Btn { visible: !a.allGood && !a.stopped; text: "Activity"; iconName: "activity"; onClicked: a.showActivity() }
        Btn { kind: "ghost"; text: a.againText; iconName: "plus"; visible: a.width > 560 || !a.output; onClicked: a.another() }
    }
}
