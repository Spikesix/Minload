pragma Singleton
import QtQuick

// Graphite-petrol enamel. One line ink (petrol) for route, current stop, primary action, focus and progress.
QtObject {
    // grounds, darkest to most raised
    // charcoal (rail) -> graphite (ground) -> petrol-tinted enamel (raised work surfaces)
    readonly property color rail: "#0d0f11"
    readonly property color ground: "#131618"
    readonly property color groundTop: "#171b1e"
    readonly property color panelTop: "#182529"
    readonly property color panel: "#141e22"
    readonly property color raised: "#1b282d"
    readonly property color hover: "#213238"
    readonly property color inset: "#0c1113"
    readonly property color line: "#243136"
    readonly property color lineStrong: "#33454c"
    readonly property color track: "#252f33"

    // porcelain text and its tinted steps
    readonly property color ink: "#e6eef0"
    readonly property color ink2: "#a3b5bb"
    readonly property color ink3: "#7f959d"

    // the line ink
    readonly property color petrol: "#33b8c9"
    readonly property color petrolHi: "#5ccbd8"
    readonly property color petrolDeep: "#11788a"
    readonly property color petrolWash: "#123139"
    readonly property color petrolLine: "#1f5862"
    readonly property color inkOnPetrol: "#03181c"

    // meaning only
    readonly property color amber: "#e8b65a"
    readonly property color amberWash: "#2a2517"
    readonly property color amberLine: "#5a4a24"
    readonly property color scarlet: "#f07468"
    readonly property color scarletWash: "#2f1a1b"
    readonly property color scarletLine: "#64302d"
    readonly property color shadow: "#99000000"

    readonly property string sans: "Overpass"
    readonly property string mono: "Overpass Mono"

    // type scale (px): station caps, meta, secondary, body, panel title, page title
    readonly property int tCaps: 11
    readonly property int tMeta: 12
    readonly property int tSmall: 13
    readonly property int tBody: 14
    readonly property int tTitle: 16
    readonly property int tLarge: 19
    readonly property int tPage: 26

    readonly property int radius: 7
    readonly property int radiusPanel: 11
    readonly property int control: 38

    readonly property bool reduce: typeof backend !== "undefined" && backend.reduceMotion
    readonly property int fast: 120
    readonly property int base: reduce ? 0 : 200
    readonly property int slow: reduce ? 0 : 340
    readonly property int travel: reduce ? 0 : 520

    function statusColor(s) {
        if (s === "Failed") return scarlet
        if (s === "Cancelled" || s === "Cancelling") return amber
        if (s === "Completed") return petrol
        if (s === "Queued") return ink3
        return petrolHi
    }
}
