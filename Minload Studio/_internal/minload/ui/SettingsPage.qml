import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

Item {
    id: page
    property var shell
    readonly property int lane: 900
    readonly property string title: "Settings"
    readonly property string subtitle: "Where things are saved, and how Minload behaves."
    readonly property var shortcuts: [
        ["Ctrl + 1 … 5", "Switch between Download, Convert, History, Engines, Settings"],
        ["Ctrl + L", "Go to the link box"],
        ["Ctrl + O", "Choose files to convert"],
        ["Ctrl + Enter", "Preview, then download, from the link box"],
        ["Ctrl + J", "Show or hide Activity"],
        ["Esc", "Close a dialog or the Activity drawer"]
    ]

    Flickable {
        id: flick
        anchors.fill: parent
        clip: true
        contentHeight: column.implicitHeight + 56
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: Scroller {}
        ColumnLayout {
            id: column
            width: Math.min(900, flick.width - 56); x: (flick.width - width) / 2; y: 24
            spacing: 14

            StationPanel {
                Layout.fillWidth: true
                title: "Saving"; stop: "passed"; open: true
                summary: "Used by Download and Convert unless you change it there."
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    PathField { path: backend.folder; iconName: "folder"; Layout.fillWidth: true; Accessible.description: "Default output folder" }
                    Btn { text: "Change…"; onClicked: page.shell.chooseOutputFolder() }
                    Btn { iconName: "reveal"; tip: "Open this folder"; onClicked: backend.openOutput(backend.folder) }
                }
                Toggle { Layout.fillWidth: true; text: "Skip links already saved to the same folder"; note: "The default for new downloads. A small archive per format sits beside your files."; checked: backend.dedupeDefault; onToggled: backend.setDedupeDefault(checked) }
            }

            StationPanel {
                id: player
                Layout.fillWidth: true
                title: "Music player"; stop: "passed"; open: true
                summary: "Copies your downloaded songs to a player plugged in over USB."
                readonly property var options: backend.playerOptions
                Component.onCompleted: backend.refreshPlayers()
                // A mirror deletes on the player, so what it would delete is shown first.
                function send(drive) {
                    var gone = options.mirror ? backend.playerRemovals(drive.path) : []
                    if (gone.length) { mirrorSheet.drive = drive; mirrorSheet.files = gone; mirrorSheet.open() }
                    else backend.sendToPlayer(drive.path, false)
                }
                Repeater {
                    model: backend.players
                    delegate: RowLayout {
                        required property var modelData
                        Layout.fillWidth: true; spacing: 12
                        Icon { name: "folder"; size: 18; color: modelData.known ? Theme.petrolHi : Theme.ink2 }
                        Txt { text: modelData.label; font.weight: Font.DemiBold }
                        Txt { Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall; text: modelData.path; wrapMode: Text.NoWrap; elide: Text.ElideMiddle }
                        Tag { visible: modelData.known; tone: "petrol"; text: "Known player" }
                        Btn { text: "Send"; iconName: "download"; kind: modelData.known ? "primary" : "secondary"; enabled: !!backend.folder; onClicked: player.send(modelData) }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    Txt { Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall; text: backend.players.length ? "Sends the audio Minload saved in the download folder and its playlist folders (songs saved with “Skip links already saved” off are left out). Nothing on the player is deleted unless you turn on the mirror below. A first send makes it a known player." : "No removable drive found. Plug the player in (as a USB drive, not a phone in MTP mode), then refresh." }
                    Btn { text: "Refresh"; iconName: "retry"; compact: true; kind: "ghost"; onClicked: backend.refreshPlayers() }
                }
                Toggle {
                    Layout.fillWidth: true; text: "Send new downloads automatically"
                    note: "When downloads bring new songs and a known player is plugged in."
                    checked: player.options.auto; onToggled: backend.setPlayerOption("auto", checked)
                }
                Toggle {
                    Layout.fillWidth: true; text: "Mirror: remove from the player what is gone from this computer"
                    note: "Songs removed from a playlist folder here are deleted from the player's copy of it, when you press Send and confirm. Other files on the player, and automatic sends, are never affected."
                    checked: player.options.mirror; onToggled: backend.setPlayerOption("mirror", checked)
                }
                Toggle {
                    Layout.fillWidth: true; text: "Plain file names on the player"
                    note: "For players that cannot find songs whose names have accents or symbols: é becomes e, & becomes and, ? is left out. Your own files keep their names. Songs already sent under their full name stay too."
                    checked: player.options.plain; onToggled: backend.setPlayerOption("plain", checked)
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    Txt { Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall; text: "Paths in the player's playlists. Players made for Windows read Folder\\song; most others want Folder/song." }
                    Segmented {
                        Layout.preferredWidth: 260
                        options: [{ label: "Folder\\song" }, { label: "Folder/song" }]
                        current: player.options.style === "slash" ? 1 : 0
                        onPicked: function(i) { backend.setPlayerOption("style", i === 1 ? "slash" : "backslash") }
                    }
                }
            }

            Sheet {
                id: mirrorSheet
                property var drive: ({})
                property var files: []
                title: "Remove " + files.length + (files.length === 1 ? " song" : " songs") + " from " + (drive.label || "the player") + "?"
                message: "They are in the player's playlist folders but no longer on this computer. New songs are copied as usual."
                confirmText: "Send and remove"; danger: true
                Txt { Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall; text: mirrorSheet.files.slice(0, 8).join("\n") + (mirrorSheet.files.length > 8 ? "\nand " + (mirrorSheet.files.length - 8) + " more" : "") }
                onConfirmed: backend.sendToPlayer(drive.path, true)
            }

            StationPanel {
                Layout.fillWidth: true
                title: "Portable data"; stop: "passed"; open: true
                summary: "Settings, history and caches live beside Minload."
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    PathField { path: backend.dataPath; iconName: "portable"; Layout.fillWidth: true; Accessible.description: "Portable data folder" }
                    Btn { iconName: "reveal"; tip: "Open the data folder"; onClicked: backend.openData() }
                }
                Txt { Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall; text: "Move or copy the whole Minload folder and everything comes along. Nothing is written to AppData, and previous AppData files are left untouched." }
            }

            StationPanel {
                Layout.fillWidth: true
                title: "Keyboard"; stop: "passed"; open: true
                summary: "Every action is reachable without the mouse."
                GridLayout {
                    Layout.fillWidth: true; columns: 2; columnSpacing: 18; rowSpacing: 10
                    Repeater {
                        model: page.shortcuts.length * 2
                        delegate: Item {
                            required property int index
                            readonly property var pair: page.shortcuts[Math.floor(index / 2)]
                            readonly property bool keyCell: index % 2 === 0
                            Layout.fillWidth: !keyCell
                            Layout.preferredWidth: keyCell ? 140 : -1
                            implicitHeight: 26
                            Rectangle {
                                visible: parent.keyCell
                                height: 26; width: keyText.implicitWidth + 16; radius: 6
                                color: Theme.inset; border.color: Theme.lineStrong
                                Rectangle { anchors.bottom: parent.bottom; x: 1; width: parent.width - 2; height: 2; radius: 6; color: Theme.line }
                                Text { id: keyText; anchors.centerIn: parent; anchors.verticalCenterOffset: 1; text: parent.parent.pair[0]; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tMeta; font.weight: Font.DemiBold }
                            }
                            Text { visible: !parent.keyCell; anchors.verticalCenter: parent.verticalCenter; width: parent.width; text: parent.pair[1]; color: Theme.ink2; font.family: Theme.sans; font.pixelSize: Theme.tSmall; elide: Text.ElideRight }
                        }
                    }
                }
            }

            StationPanel {
                Layout.fillWidth: true
                title: "About"; stop: "passed"; open: true
                summary: "Minload Studio " + backend.appVersion + " beta · MIT licence"
                Txt { Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall; text: "A local front end for yt-dlp (Unlicense), FFmpeg (GPL builds from BtbN/FFmpeg-Builds) and Deno (MIT). Set in Overpass (SIL Open Font License). No accounts, no telemetry, no server." }
            }
        }
    }
}
