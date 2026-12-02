import QtQuick
import QtQuick.Layouts
import "."
import "time.js" as Time

// Start and end of a part, typed as seconds, m:ss or h:mm:ss. Empty start = from the beginning, empty end = to the end.
ColumnLayout {
    id: part
    property string startText: ""
    property string endText: ""
    property real length: 0
    property string what: "video"
    property string note: ""
    readonly property var start: Time.parse(startText)
    readonly property var end: Time.parse(endText)
    readonly property string error: Time.problem(start, end, length, what)
    readonly property bool active: !error && ((start !== null && start > 0) || end !== null)
    spacing: 6

    RowLayout {
        spacing: 8
        Field {
            Layout.preferredWidth: 104
            placeholderText: "0:00"
            text: part.startText
            onTextEdited: part.startText = text
            Accessible.name: "Start of the part"
            font.features: { "tnum": 1 }
        }
        Txt { text: "to"; tone: 3; font.pixelSize: Theme.tSmall }
        Field {
            Layout.preferredWidth: 104
            placeholderText: part.length > 0 ? Time.clock(part.length) : "end"
            text: part.endText
            onTextEdited: part.endText = text
            Accessible.name: "End of the part"
            font.features: { "tnum": 1 }
        }
        Txt {
            Layout.fillWidth: true; Layout.leftMargin: 6
            tone: 3; font.pixelSize: Theme.tSmall
            visible: !part.error.length
            readonly property real until: part.end !== null ? (part.length > 0 ? Math.min(part.end, part.length) : part.end) : part.length
            text: !part.active ? "Leave both empty to keep the whole " + part.what + "."
                : (until > 0 ? "Keeps " + Time.clock(until - (part.start || 0)) + "." : "From " + Time.clock(part.start) + " to the end.") + (part.note ? " " + part.note : "")
        }
    }
    Txt { visible: part.error.length > 0; Layout.fillWidth: true; color: Theme.scarlet; font.pixelSize: Theme.tSmall; text: part.error }
}
