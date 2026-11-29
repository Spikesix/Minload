import QtQuick
import QtQuick.Shapes
import "."

// Small activity indicator. RotationAnimator runs on the render thread, so it keeps turning while the app is busy.
Item {
    id: sp
    property real size: 16
    property color color: Theme.petrolHi
    property bool running: visible
    width: size; height: size
    implicitWidth: size; implicitHeight: size
    Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: 2; border.color: Qt.rgba(sp.color.r, sp.color.g, sp.color.b, .22) }
    Shape {
        id: arc
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: "transparent"; strokeColor: sp.color; strokeWidth: 2; capStyle: ShapePath.RoundCap
            PathAngleArc { centerX: sp.size / 2; centerY: sp.size / 2; radiusX: sp.size / 2 - 1; radiusY: sp.size / 2 - 1; startAngle: -90; sweepAngle: 100 }
        }
        RotationAnimator on rotation {
            running: sp.running; from: 0; to: 360; loops: Animation.Infinite
            duration: Theme.reduce ? 2400 : 900
        }
    }
}
