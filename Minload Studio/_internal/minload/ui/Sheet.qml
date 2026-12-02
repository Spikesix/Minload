import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Effects
import "."

// Styled modal for the few moments that need protected focus: confirmations and the engine log.
Popup {
    id: sheet
    property string title: ""
    property string message: ""
    property string confirmText: ""
    property string cancelText: "Cancel"
    property bool danger: false
    default property alias body: extra.data
    signal confirmed()
    modal: true; focus: true
    anchors.centerIn: Overlay.overlay
    width: 480
    padding: 0
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    Overlay.modal: Rectangle { color: "#b3040a0c" }
    enter: Transition { ParallelAnimation {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.reduce ? 0 : 160 }
        NumberAnimation { property: "scale"; from: Theme.reduce ? 1 : .97; to: 1; duration: Theme.base; easing.type: Easing.OutCubic } } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Theme.reduce ? 0 : 110 } }
    background: Item {
        RectangularShadow { anchors.fill: bg; offset.y: 18; blur: 48; spread: -8; radius: bg.radius; color: "#cc000000" }
        Rectangle {
            id: bg; anchors.fill: parent; radius: 14; border.color: Theme.lineStrong
            gradient: Gradient { GradientStop { position: 0; color: Theme.panelTop } GradientStop { position: 1; color: Theme.panel } }
        }
    }
    contentItem: ColumnLayout {
        spacing: 0
        ColumnLayout {
            Layout.fillWidth: true; Layout.margins: 24; spacing: 10
            Text { text: sheet.title; color: Theme.ink; font.family: Theme.sans; font.pixelSize: Theme.tLarge; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Txt { visible: sheet.message.length > 0; text: sheet.message; tone: 2; Layout.fillWidth: true }
            ColumnLayout { id: extra; Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10 }
        }
        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: Theme.line }
        RowLayout {
            Layout.fillWidth: true; Layout.margins: 16; spacing: 10
            Item { Layout.fillWidth: true }
            Btn { text: sheet.cancelText; kind: sheet.confirmText.length ? "ghost" : "secondary"; onClicked: sheet.close() }
            Btn { visible: sheet.confirmText.length > 0; text: sheet.confirmText; kind: sheet.danger ? "danger" : "primary"; onClicked: { sheet.confirmed(); sheet.close() } }
        }
    }
}
