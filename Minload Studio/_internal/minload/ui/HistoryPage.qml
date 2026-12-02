import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// Arrivals board: every finished, failed or cancelled job with its file, profile and time.
Item {
    id: page
    property var shell
    readonly property int lane: 1040
    readonly property string title: "History"
    readonly property string subtitle: "Every arrival, with its file and how it was made."
    property int filter: 0
    property string query: search.text.trim().toLowerCase()

    function matches(r) {
        if (filter === 1 && r.kind !== "Download") return false
        if (filter === 2 && r.kind !== "Convert") return false
        if (filter === 3 && r.status === "Completed") return false
        if (!query.length) return true
        return (r.title + " " + r.source + " " + r.output + " " + r.profile).toLowerCase().indexOf(query) >= 0
    }
    function dayOf(iso) {
        var d = new Date(iso); if (isNaN(d.getTime())) return "Earlier"
        var today = new Date(); today.setHours(0, 0, 0, 0)
        var that = new Date(d); that.setHours(0, 0, 0, 0)
        var diff = Math.round((today - that) / 86400000)
        return diff === 0 ? "Today" : diff === 1 ? "Yesterday" : Qt.formatDate(d, "dddd d MMMM yyyy")
    }
    function timeOf(iso) { var d = new Date(iso); return isNaN(d.getTime()) ? "" : Qt.formatTime(d, "HH:mm") }
    readonly property var rows: {
        var out = [], last = ""
        var recs = backend.records
        for (var i = 0; i < recs.length; i++) {
            var r = recs[i]
            if (!matches(r)) continue
            var day = dayOf(r.date)
            if (day !== last) { out.push({ header: true, day: day }); last = day }
            out.push({ header: false, rec: r })
        }
        return out
    }
    readonly property int shown: rows.filter(function(x) { return !x.header }).length

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        Item {
            Layout.fillWidth: true; Layout.preferredHeight: 62
            RowLayout {
                width: Math.min(1040, parent.width - 56); x: (parent.width - width) / 2
                anchors.verticalCenter: parent.verticalCenter
                spacing: 12
                Field { id: search; leadingIcon: "search"; placeholderText: "Search titles, links and files"; Layout.fillWidth: true; Layout.minimumWidth: 180; Layout.maximumWidth: 340; Accessible.name: "Search history" }
                Segmented {
                    Layout.preferredWidth: 392
                    options: [{ label: "All" }, { label: "Downloads" }, { label: "Conversions" }, { label: "Issues" }]
                    current: page.filter
                    onPicked: function(i) { page.filter = i }
                }
                Item { Layout.fillWidth: true; Layout.minimumWidth: 0 }
                Text { visible: page.width > 820; text: page.shown + (page.shown === 1 ? " arrival" : " arrivals"); color: Theme.ink3; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.features: { "tnum": 1 } }
                Btn { tip: "Clear all history"; kind: "ghost"; iconName: "trash"; enabled: backend.records.length > 0; onClicked: page.shell.confirmClearHistory() }
            }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }

        Item {
            Layout.fillWidth: true; Layout.fillHeight: true
            Panel {
                id: board
                width: Math.min(1040, parent.width - 56); x: (parent.width - width) / 2
                y: 22; height: parent.height - 44
                padding: 0
                visible: page.shown > 0
                // column heads
                Item {
                    width: board.width; height: 40
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 20; spacing: 16
                        Caps { text: "Arrived"; Layout.preferredWidth: 52 }
                        Caps { text: "Title"; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.leftMargin: 34 }
                        Caps { text: "Profile"; Layout.preferredWidth: 140 }
                        Item { Layout.preferredWidth: 196 }
                    }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
                }
                ListView {
                    id: list
                    y: 40; width: board.width; height: board.height - 40
                    clip: true
                    model: page.rows
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: Scroller {}
                    delegate: Loader {
                        required property var modelData
                        required property int index
                        width: list.width
                        sourceComponent: modelData.header ? dayHead : recordRow
                        property var item_: modelData
                    }
                }
            }
            Component {
                id: dayHead
                Item {
                    height: 36
                    Text {
                        x: 20; anchors.bottom: parent.bottom; anchors.bottomMargin: 7
                        text: parent.parent ? parent.parent.item_.day : ""
                        color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.weight: Font.Bold
                    }
                }
            }
            Component {
                id: recordRow
                Rectangle {
                    id: rowItem
                    readonly property var r: parent && parent.item_ ? parent.item_.rec : ({})
                    height: 62
                    color: hov.hovered ? Theme.raised : "transparent"
                    Behavior on color { ColorAnimation { duration: Theme.fast } }
                    HoverHandler { id: hov }
                    Rectangle { anchors.top: parent.top; x: 20; width: parent.width - 40; height: 1; color: Theme.line; opacity: .6 }
                    RowLayout {
                        anchors.fill: parent; anchors.leftMargin: 20; anchors.rightMargin: 16; spacing: 16
                        Text { text: page.timeOf(rowItem.r.date); color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tSmall; font.features: { "tnum": 1 }; Layout.preferredWidth: 52 }
                        Rectangle {
                            Layout.preferredWidth: 18; Layout.preferredHeight: 18; radius: 9
                            color: rowItem.r.status === "Completed" ? Theme.petrol : rowItem.r.status === "Failed" ? Theme.scarletWash : Theme.amberWash
                            border.width: 2
                            border.color: rowItem.r.status === "Completed" ? Theme.petrolHi : rowItem.r.status === "Failed" ? Theme.scarlet : Theme.amber
                            Icon { anchors.centerIn: parent; size: 11; stroke: 2.4; name: rowItem.r.status === "Completed" ? "check" : rowItem.r.status === "Failed" ? "x" : "minus"; color: rowItem.r.status === "Completed" ? Theme.inkOnPetrol : rowItem.r.status === "Failed" ? Theme.scarlet : Theme.amber }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.preferredWidth: 1; spacing: 2
                            RowLayout {
                                Layout.fillWidth: true; spacing: 8
                                Icon { name: rowItem.r.kind === "Convert" ? "convert" : "download"; size: 14; color: Theme.ink3 }
                                Text { Layout.fillWidth: true; text: rowItem.r.title || ""; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tBody; font.weight: Font.DemiBold; elide: Text.ElideRight }
                            }
                            Text {
                                Layout.fillWidth: true
                                text: rowItem.r.status === "Completed" ? (rowItem.r.output || rowItem.r.detail || "") : (rowItem.r.status + (rowItem.r.detail ? " · " + rowItem.r.detail : ""))
                                color: rowItem.r.status === "Failed" ? Theme.scarlet : Theme.ink3
                                font.family: rowItem.r.status === "Completed" && rowItem.r.output ? Theme.mono : Theme.sans; font.pixelSize: Theme.tMeta
                                elide: rowItem.r.status === "Completed" && rowItem.r.output ? Text.ElideMiddle : Text.ElideRight
                            }
                        }
                        Text { text: rowItem.r.profile || rowItem.r.kind || ""; color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tSmall; elide: Text.ElideRight; Layout.preferredWidth: 140 }
                        Row {
                            Layout.preferredWidth: 196; layoutDirection: Qt.RightToLeft; spacing: 6
                            Btn { compact: true; kind: "ghost"; iconName: "x"; tip: "Remove from history (the file stays)"; onClicked: backend.removeHistory(rowItem.r.id) }
                            Btn { compact: true; iconName: "retry"; tip: rowItem.r.kind === "Convert" ? "Convert this file again" : "Download this link again"; visible: !!rowItem.r.source; onClicked: page.shell.runAgain(rowItem.r) }
                            Btn { compact: true; iconName: "reveal"; tip: "Show in folder"; visible: !!rowItem.r.output; onClicked: backend.revealOutput(rowItem.r.output) }
                            Btn { compact: true; text: "Open"; visible: !!rowItem.r.output && rowItem.r.status === "Completed"; onClicked: backend.openOutput(rowItem.r.output) }
                        }
                    }
                }
            }
            // empty and filtered-empty states
            ColumnLayout {
                anchors.centerIn: parent
                width: Math.min(420, parent.width - 80)
                visible: page.shown === 0
                spacing: 12
                Item {
                    Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: 180; Layout.preferredHeight: 26
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; x: 8; width: parent.width - 16; height: 4; radius: 2; color: Theme.track }
                    Repeater { model: 3; delegate: Rectangle { required property int index; width: index === 2 ? 22 : 14; height: width; radius: width / 2; anchors.verticalCenter: parent.verticalCenter; x: 8 + index * (164) / 2 - width / 2; color: Theme.ground; border.width: index === 2 ? 4 : 2; border.color: index === 2 ? Theme.ink3 : Theme.lineStrong } }
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: backend.records.length ? "Nothing matches" : "No arrivals yet"
                    color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tLarge; font.weight: Font.DemiBold
                }
                Txt {
                    Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; tone: 2
                    text: backend.records.length ? "No arrivals fit this search and filter." : "Finished downloads and conversions land here with their file, profile and time, so you can open, reveal or run them again."
                }
                Row {
                    Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 6; spacing: 10
                    Btn { visible: backend.records.length > 0; text: "Clear search"; onClicked: { search.text = ""; page.filter = 0 } }
                    Btn { visible: backend.records.length === 0; text: "Start a download"; kind: "primary"; iconName: "download"; onClicked: page.shell.goTo(0) }
                    Btn { visible: backend.records.length === 0; text: "Convert a file"; iconName: "convert"; onClicked: page.shell.goTo(1) }
                }
            }
        }
    }
}
