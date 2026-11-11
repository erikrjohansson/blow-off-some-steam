import QtQuick

// A small Santa hat drawn in code: red cone drooping to the right, white brim and bobble.
// Used on the drawer title and (in winter) on the Fly Hunt flies.
Canvas {
  id: hat
  property color red: "#d8343a"
  property color shade: "#9e1f2a"
  property color fur: "#f6f8fc"
  property color furShade: "#c9d3e2"
  onWidthChanged: requestPaint()
  onHeightChanged: requestPaint()
  onRedChanged: requestPaint()
  onPaint: {
    var c = getContext("2d"), w = width, h = height
    c.reset()
    // Cone: from the brim's left end, up and over to a drooping tip on the right.
    var cone = c.createLinearGradient(0, 0, w, h)
    cone.addColorStop(0, red); cone.addColorStop(1, shade)
    c.fillStyle = cone
    c.beginPath()
    c.moveTo(w * 0.10, h * 0.78)
    c.bezierCurveTo(w * 0.18, h * 0.18, w * 0.62, h * 0.02, w * 0.88, h * 0.34)
    c.bezierCurveTo(w * 0.80, h * 0.36, w * 0.74, h * 0.48, w * 0.80, h * 0.78)
    c.closePath(); c.fill()
    // Brim: a fluffy white band with a soft shade underneath.
    var brim = c.createLinearGradient(0, h * 0.66, 0, h)
    brim.addColorStop(0, fur); brim.addColorStop(1, furShade)
    c.fillStyle = brim
    c.beginPath()
    c.moveTo(w * 0.04, h * 0.80)
    c.quadraticCurveTo(w * 0.02, h * 0.64, w * 0.16, h * 0.66)
    c.lineTo(w * 0.80, h * 0.66)
    c.quadraticCurveTo(w * 0.94, h * 0.66, w * 0.90, h * 0.82)
    c.quadraticCurveTo(w * 0.90, h * 0.98, w * 0.76, h * 0.97)
    c.lineTo(w * 0.16, h * 0.97)
    c.quadraticCurveTo(w * 0.04, h * 0.97, w * 0.04, h * 0.80)
    c.fill()
    // Bobble on the tip.
    var r = w * 0.12, bx = w * 0.86, by = h * 0.36
    var ball = c.createRadialGradient(bx - r * 0.35, by - r * 0.35, r * 0.1, bx, by, r)
    ball.addColorStop(0, fur); ball.addColorStop(1, furShade)
    c.fillStyle = ball
    c.beginPath(); c.arc(bx, by, r, 0, Math.PI * 2); c.fill()
  }
}
