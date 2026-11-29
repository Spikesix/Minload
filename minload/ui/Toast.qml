import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import "."

// Transient announcement for backend notices. Errors stay longer and can be dismissed.
Item {
    id: toast
    property string text: ""
    property string tone: "info"
    property bool shown: false
    width: Math.min(580, row.implicitWidth + 32)
    height: 46
    opacity: shown ? 1 : 0
    visible: opacity > 0
    transform: Translate { y: toast.shown ? 0 : 12; Behavior on y { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } } }
    Behavior on opacity { NumberAnimation { duration: Theme.reduce ? 0 : 180 } }
    function show(message, kind) {
        if (!message) return
        text = message; tone = kind || "info"; shown = true
        hide.interval = tone === "error" ? 9000 : 4200; hide.restart()
    }
    Timer { id: hide; onTriggered: toast.shown = false }
    RectangularShadow { anchors.fill: face; offset.y: 8; blur: 24; spread: -4; radius: face.radius; color: "#99000000" }
    Rectangle {
        id: face
        anchors.fill: parent; radius: 10
        color: toast.tone === "error" ? "#2a1819" : "#1a2a30"
        border.color: toast.tone === "error" ? Theme.scarletLine : toast.tone === "success" ? Theme.petrolLine : Theme.lineStrong
    }
    RowLayout {
        id: row
        anchors.verticalCenter: parent.verticalCenter
        x: 16; width: parent.width - 24
        spacing: 10
        Icon {
            name: toast.tone === "error" ? "alert" : toast.tone === "success" ? "check" : "info"
            color: toast.tone === "error" ? Theme.scarlet : toast.tone === "success" ? Theme.petrolHi : Theme.ink2
            size: 17
        }
        Text {
            Layout.fillWidth: true; Layout.maximumWidth: 460
            text: toast.text; color: Theme.ink; elide: Text.ElideRight
            font.family: Theme.sans; font.pixelSize: Theme.tSmall
        }
        Btn { kind: "ghost"; compact: true; iconName: "x"; tip: "Dismiss"; onClicked: toast.shown = false }
    }
}
