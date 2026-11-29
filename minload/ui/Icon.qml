import QtQuick
import QtQuick.Shapes

// Authored 24-unit line icons, one stroke weight, recoloured live.
Item {
    id: icon
    property string name: "file"
    property color color: "#e6eef0"
    property real size: 18
    property real stroke: size <= 16 ? 1.5 : 1.7
    implicitWidth: size; implicitHeight: size
    width: size; height: size

    readonly property var paths: ({
        "download": "M12 4v11 M7 10.5l5 5 5-5 M5 20h14",
        "convert": "M4 8h14 M14.5 4.5L18 8l-3.5 3.5 M20 16H6 M9.5 12.5L6 16l3.5 3.5",
        "history": "M3.5 12a8.5 8.5 0 1 0 2.6-6.1 M3.5 4.5v4h4 M12 8v4.5l3 2",
        "engines": "M7.5 7.5h9v9h-9z M10 3.5v4 M14 3.5v4 M10 16.5v4 M14 16.5v4 M3.5 10h4 M3.5 14h4 M16.5 10h4 M16.5 14h4",
        "settings": "M4 7h9 M17 7h3 M15 4.8v4.4 M4 17h3 M11 17h9 M9 14.8v4.4",
        "link": "M10.5 13.5a3.8 3.8 0 0 0 5.4 0l3-3a3.8 3.8 0 0 0-5.4-5.4l-1.2 1.2 M13.5 10.5a3.8 3.8 0 0 0-5.4 0l-3 3a3.8 3.8 0 0 0 5.4 5.4l1.2-1.2",
        "paste": "M9 3.5h6v3H9z M9 5H6v15.5h12V5h-3 M9 11h6 M9 15h4",
        "preview": "M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
        "file": "M14 3.5H6v17h12v-13z M14 3.5v4h4",
        "folder": "M3.5 6.5h5.5l2 2h9.5v10h-17z",
        "reveal": "M3.5 6.5h5.5l2 2h9.5v10h-17z M10 13.5h5 M13 11.5l2 2-2 2",
        "check": "M5 12.5l4.5 4.5L19 7.5",
        "x": "M6.5 6.5l11 11 M17.5 6.5l-11 11",
        "alert": "M12 4l9 16H3z M12 10v4.5 M11.4 17.3h1.2",
        "retry": "M19.5 12a7.5 7.5 0 1 1-2.2-5.3 M19.5 4.5v4.5H15",
        "logs": "M4.5 5.5h15v13h-15z M8 10l2.5 2-2.5 2 M12.5 14.5h3.5",
        "open": "M14 4h6v6 M20 4l-8.5 8.5 M18 14v6H4V6h6",
        "activity": "M3 12h4l2.5-6 5 12 2.5-6h4",
        "chevronDown": "M6.5 9.5l5.5 5.5 5.5-5.5",
        "chevronRight": "M9.5 6.5l5.5 5.5-5.5 5.5",
        "arrowRight": "M5 12h14 M13.5 6.5L19 12l-5.5 5.5",
        "trash": "M4.5 7h15 M9.5 7V4.5h5V7 M6.5 7l1 13h9l1-13 M10.5 11v5 M13.5 11v5",
        "audio": "M9 17.5V5.5l10.5-2v12 M9 17.5a2.8 2.8 0 1 1-5.6 0 2.8 2.8 0 0 1 5.6 0z M19.5 15.5a2.8 2.8 0 1 1-5.6 0 2.8 2.8 0 0 1 5.6 0z",
        "video": "M3.5 6.5h12v11h-12z M15.5 10.5l5-3v9l-5-3",
        "plus": "M12 5v14 M5 12h14",
        "playlist": "M4 6.5h12 M4 11h12 M4 15.5h7 M15.5 14v6.5l5-3.2z",
        "stop": "M7.5 7.5h9v9h-9z",
        "copy": "M8.5 8.5h11v11h-11z M15.5 8.5v-4h-11v11h4",
        "shield": "M12 3.5l7.5 3v5.5c0 4.5-3.2 7.4-7.5 8.5-4.3-1.1-7.5-4-7.5-8.5V6.5z M8.8 12l2.3 2.3 4.2-4.3",
        "computer": "M3.5 5h17v11h-17z M8.5 20h7 M12 16v4",
        "portable": "M3.5 7.5L12 3.5l8.5 4v9L12 20.5l-8.5-4z M3.5 7.5l8.5 4 8.5-4 M12 11.5v9",
        "keyboard": "M3 6.5h18v11H3z M6.5 10h1 M10 10h1 M13.5 10h1 M17 10h1 M7.5 14h9",
        "info": "M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17z M12 11v5.5 M11.4 7.8h1.2",
        "drop": "M12 15V4.5 M7.5 9L12 4.5 16.5 9 M4 14.5v5.5h16v-5.5",
        "search": "M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13z M15.5 15.5L20 20",
        "update": "M12 20V9 M7.5 13.5L12 9l4.5 4.5 M4 4h16",
        "clock": "M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 0 0 0-17z M12 7.5V12l3 2",
        "minus": "M5 12h14",
        "menu": "M4 7h16 M4 12h16 M4 17h16",
        "panel": "M3.5 4.5h17v15h-17z M14.5 4.5v15"
    })

    Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: "transparent"
            strokeColor: icon.color
            strokeWidth: icon.stroke   // ShapePath.scale moves the path only; the stroke stays in screen pixels
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            scale: Qt.size(icon.size / 24, icon.size / 24)
            PathSvg { path: icon.paths[icon.name] || icon.paths["file"] }
        }
    }
}
