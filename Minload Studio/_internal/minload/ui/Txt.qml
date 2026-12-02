import QtQuick
import "."

// Body text with the app's defaults: Overpass, porcelain, wraps.
Text {
    property int tone: 1   // 1 ink, 2 secondary, 3 tertiary
    color: tone === 1 ? Theme.ink : tone === 2 ? Theme.ink2 : Theme.ink3
    font.family: Theme.sans
    font.pixelSize: Theme.tBody
    wrapMode: Text.WordWrap
    linkColor: Theme.petrolHi
    textFormat: Text.PlainText
}
