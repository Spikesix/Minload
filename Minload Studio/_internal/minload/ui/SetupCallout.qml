import QtQuick
import "."

Callout {
    id: s
    property var shell
    property string needs: ""
    tone: "amber"; iconName: backend.installing ? "update" : "engines"
    heading: backend.installing ? "Installing engines…" : "Engines needed first"
    text: backend.installing ? (backend.notice || "Working…") : "This line runs on " + needs + ". Install portable copies, or use copies already on this computer."
    Btn { text: backend.installing ? "View progress" : "Set up engines"; kind: backend.installing ? "secondary" : "primary"; compact: true; iconName: "arrowRight"; trailingIcon: true; onClicked: s.shell.goTo(3) }
}
