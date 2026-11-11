import QtQuick
import "HatArt.js" as HatArt

// A small Santa hat drawn in code (HatArt.js). Used on the drawer title and,
// in winter, on the Fly Hunt flies; `gold` dresses a golden fly.
Canvas {
  id: hat
  property bool gold: false
  property color red: gold ? HatArt.goldRed : HatArt.red
  property color shade: gold ? HatArt.goldShade : HatArt.shade
  onWidthChanged: requestPaint()
  onHeightChanged: requestPaint()
  onRedChanged: requestPaint()
  onPaint: {
    var c = getContext("2d")
    c.reset()
    HatArt.paint(c, width, height, red, shade, HatArt.fur, HatArt.furShade)
  }
}
