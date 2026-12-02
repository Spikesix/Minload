import QtQuick
import QtQuick.Controls
import "."

// Single-line inset field. Read-only fields show paths in the mono face (paths are data).
TextField {
    id: f
    property bool monoText: false
    property string leadingIcon: ""
    implicitHeight: Theme.control
    leftPadding: leadingIcon.length ? 36 : 12; rightPadding: 12
    topPadding: 2
    color: Theme.ink
    placeholderTextColor: Theme.ink3
    selectionColor: Theme.petrolDeep
    selectedTextColor: Theme.ink
    font.family: monoText ? Theme.mono : Theme.sans
    font.pixelSize: monoText ? Theme.tSmall - 1 : Theme.tBody
    selectByMouse: true
    verticalAlignment: TextInput.AlignVCenter
    background: Rectangle {
        radius: Theme.radius
        color: Theme.inset
        border.width: f.activeFocus && !f.readOnly ? 2 : 1
        border.color: f.activeFocus && !f.readOnly ? Theme.petrol : f.hovered ? Theme.lineStrong : Theme.line
        Behavior on border.color { ColorAnimation { duration: Theme.fast } }
        Icon { visible: f.leadingIcon.length > 0; name: f.leadingIcon || "file"; size: 16; color: Theme.ink3; x: 12; anchors.verticalCenter: parent.verticalCenter }
    }
}
