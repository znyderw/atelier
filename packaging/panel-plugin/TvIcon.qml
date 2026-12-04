import QtQuick
import QtQuick.Shapes

// Tube TV drawn on a 24-unit grid in one color, so it follows the bar like the
// other icons. BarIconContent scales it to the bar icon size.
Item {
  id: root
  property color color: "white"
  property real stroke: 1.7
  width: 24; height: 24

  Shape {
    anchors.fill: parent
    preferredRendererType: Shape.CurveRenderer
    // antennas
    ShapePath {
      strokeColor: root.color; strokeWidth: 1.3; fillColor: "transparent"; capStyle: ShapePath.RoundCap
      startX: 12; startY: 6.2
      PathLine { x: 7.2; y: 1.9 }
      PathMove { x: 12; y: 6.2 }
      PathLine { x: 16.8; y: 1.9 }
    }
    // cabinet
    ShapePath {
      strokeColor: root.color; strokeWidth: root.stroke; fillColor: "transparent"; joinStyle: ShapePath.RoundJoin
      PathRectangle { x: 2.2; y: 6.4; width: 19.6; height: 14.2; radius: 3 }
    }
    // screen
    ShapePath {
      strokeColor: "transparent"; fillColor: root.color
      PathRectangle { x: 4.7; y: 8.8; width: 14.6; height: 7.4; radius: 2 }
    }
    // feet
    ShapePath {
      strokeColor: "transparent"; fillColor: root.color
      PathRectangle { x: 4.6; y: 20.4; width: 2.6; height: 2; radius: 0.6 }
      PathRectangle { x: 16.8; y: 20.4; width: 2.6; height: 2; radius: 0.6 }
    }
    // antenna tips, knobs and dial
    ShapePath {
      strokeColor: "transparent"; fillColor: root.color
      PathAngleArc { centerX: 7.2; centerY: 1.9; radiusX: 1.15; radiusY: 1.15; startAngle: 0; sweepAngle: 360 }
    }
    ShapePath {
      strokeColor: "transparent"; fillColor: root.color
      PathAngleArc { centerX: 16.8; centerY: 1.9; radiusX: 1.15; radiusY: 1.15; startAngle: 0; sweepAngle: 360 }
    }
    ShapePath {
      strokeColor: "transparent"; fillColor: root.color
      PathAngleArc { centerX: 6.6; centerY: 18.3; radiusX: 0.8; radiusY: 0.8; startAngle: 0; sweepAngle: 360 }
    }
    ShapePath {
      strokeColor: "transparent"; fillColor: root.color
      PathAngleArc { centerX: 8.9; centerY: 18.3; radiusX: 0.8; radiusY: 0.8; startAngle: 0; sweepAngle: 360 }
    }
    ShapePath {
      strokeColor: "transparent"; fillColor: root.color
      PathAngleArc { centerX: 11.2; centerY: 18.3; radiusX: 0.8; radiusY: 0.8; startAngle: 0; sweepAngle: 360 }
    }
    ShapePath {
      strokeColor: root.color; strokeWidth: 1.1; fillColor: "transparent"
      PathAngleArc { centerX: 17.4; centerY: 18.3; radiusX: 1.4; radiusY: 1.4; startAngle: 0; sweepAngle: 360 }
    }
  }
}
