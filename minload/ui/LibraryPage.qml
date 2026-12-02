import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// The download folder as a library: what Minload saved, whether it is all still there, and the music player.
Item {
    id: page
    property var shell
    readonly property int lane: 900
    readonly property string title: "Library"
    readonly property string subtitle: "What is in your download folder, whether it is complete, and your music player."
    readonly property var rows: backend.libraryRows
    readonly property int songs: rows.reduce(function(t, r) { return t + r.songs }, 0)
    function day(iso) { var d = new Date(iso); return isNaN(d.getTime()) ? "" : Qt.formatDate(d, "d MMM yyyy") }
    onVisibleChanged: if (visible) { backend.refreshLibrary(); backend.refreshPlayers() }
    Connections { target: backend; function onSettingsChanged() { if (page.visible) backend.refreshLibrary() } }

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
                title: "Folders"; stop: "passed"; open: true
                summary: page.rows.length ? page.rows.length + (page.rows.length === 1 ? " folder, " : " folders, ") + page.songs + (page.songs === 1 ? " file" : " files") : "Nothing downloaded here yet."
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    PathField { path: backend.folder; iconName: "folder"; Layout.fillWidth: true; Accessible.description: "Download folder" }
                    Btn { text: "Change…"; onClicked: page.shell.chooseOutputFolder() }
                    Btn { text: "Check again"; iconName: "retry"; kind: "ghost"; onClicked: backend.refreshLibrary() }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 12
                    Txt { Layout.fillWidth: true; tone: 2; font.pixelSize: Theme.tSmall; text: "To update playlists, load a newer NewPipe backup or export: Download shows what is new in each one." }
                    Btn { text: "Update from a backup…"; iconName: "playlist"; onClicked: page.shell.choosePlaylists() }
                }
                Repeater {
                    model: page.rows
                    delegate: ColumnLayout {
                        required property var modelData
                        readonly property var r: modelData
                        readonly property bool fine: r.missing === 0 && !r.leftover
                        Layout.fillWidth: true; spacing: 4
                        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
                        RowLayout {
                            Layout.fillWidth: true; Layout.topMargin: 6; spacing: 12
                            Icon { name: r.name ? "playlist" : "folder"; size: 18; color: fine ? Theme.petrolHi : Theme.amber }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 2
                                Txt { Layout.fillWidth: true; text: r.name || "Download folder"; font.weight: Font.DemiBold; wrapMode: Text.NoWrap; elide: Text.ElideRight }
                                Txt {
                                    Layout.fillWidth: true; tone: 3; font.pixelSize: Theme.tSmall; wrapMode: Text.NoWrap; elide: Text.ElideRight
                                    text: [r.songs + (r.songs === 1 ? " file" : " files"), r.formats.join(", "), r.updated ? "last added " + page.day(r.updated) : ""].filter(function(x) { return x }).join("  ·  ")
                                }
                            }
                            Tag { visible: fine; tone: "petrol"; text: "Complete" }
                            Tag { visible: r.missing > 0; tone: "amber"; iconName: "alert"; text: r.missing + (r.missing === 1 ? " file gone" : " files gone") }
                            Tag { visible: r.leftover; tone: "amber"; text: "Unfinished download" }
                            Btn { visible: r.missing > 0; text: "Download again"; iconName: "download"; compact: true; onClicked: backend.repairFolder(r.path) }
                            Btn { iconName: "reveal"; tip: "Open this folder"; kind: "ghost"; compact: true; onClicked: backend.openOutput(r.path) }
                        }
                        Txt {
                            visible: r.foreign > 0 || r.unchecked > 0
                            Layout.fillWidth: true; Layout.leftMargin: 30; tone: 3; font.pixelSize: Theme.tSmall
                            text: [r.foreign ? r.foreign + (r.foreign === 1 ? " file is" : " files are") + " not tied to a video (left as they are)" : "",
                                   r.unchecked ? r.unchecked + (r.unchecked === 1 ? " song" : " songs") + " saved before Minload listed its files, under a name without the video id: not checked" : ""].filter(function(x) { return x }).join(". ")
                        }
                    }
                }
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

        }
    }
}
