import QtQuick
import "."

// Holds one page. The visible page loads at once; the others incubate asynchronously after the first frame.
Loader {
    id: slot
    property int index: 0
    property bool forced: false
    property int currentPage: 0
    property bool warm: false
    readonly property bool shown: currentPage === index
    anchors.fill: parent
    active: shown || forced || warm
    asynchronous: !shown && !forced
    opacity: shown ? 1 : 0
    visible: opacity > 0 && status === Loader.Ready
    Behavior on opacity { NumberAnimation { duration: Theme.reduce ? 0 : 160 } }
    onShownChanged: if (shown && status === Loader.Loading) asynchronous = false
}
