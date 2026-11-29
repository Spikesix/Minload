import QtQuick
import "."

// Station-sign label: tracked uppercase, only for station names and column heads.
Text {
    color: Theme.ink3
    font.family: Theme.sans
    font.pixelSize: Theme.tCaps
    font.weight: Font.Bold
    font.letterSpacing: 1.3
    font.capitalization: Font.AllUppercase
}
