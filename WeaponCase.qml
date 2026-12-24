import QtQuick
import qs.Commons
import qs.Ui
import "FlyRound.js" as Rules
import "Season.js" as Season

Panel {
  id: root
  moduleName: "io.github.ejuro.blow-off-some-steam"
  ipcTarget: "io.github.ejuro.blow-off-some-steam"
  manageIpc: false

  property var anchorItem: null
  property var hostWidget: null
  property var arena: null
  property bool doorsOpen: false
  property bool doorAnimationEnabled: true
  property bool launching: false
  property bool recordsTab: false
  // The How to play page, opened with the ? button; Esc or ← goes back.
  property bool helpOpen: false
  property string pendingWeapon: ""
  readonly property string mode: arena ? arena.mode : "free"
  readonly property var bests: arena ? arena.flyRecords.bests : ({})
  readonly property bool soundMuted: arena ? arena.soundMuted : false
  readonly property var modes: [
    { id: "free", label: "Free play", detail: "no goal, just steam" },
    { id: "targets", label: "Targets", detail: "roaming bullseye" },
    { id: "hunt", label: "Fly Hunt", detail: Season.winter ? "40 s · winter edition" : "40 s · one weapon" },
    { id: "destruction", label: "Destruction", detail: "wreck a frozen desktop" }
  ]
  readonly property var weaponTitles: [
    { id: "glock", title: "GLOCK P80" }, { id: "revolver", title: "COLT 45" },
    { id: "ak47", title: "AK-47" }, { id: "mp5a3", title: "MP5A3" },
    { id: "bazooka", title: "M20" }, { id: "lightsaber", title: "LIGHTSABER" }
  ]
  readonly property var barIdentity: hostWidget || root
  readonly property color foreground: bar ? bar.foreground : Color.foreground
  readonly property color accent: Color.accent
  readonly property string fontFamily: bar ? bar.fontFamily : Style.font.family
  // Winter edition (Season.js): gift-wrapped cabinet, snow and a Santa hat on the title.
  readonly property bool winter: Season.winter
  readonly property color ribbonGold: "#f2c14e"
  readonly property color ribbonLight: "#ffe39a"
  readonly property color ribbonDark: "#b9852b"

  function open() {
    cabinetScroll.contentY = 0
    helpOpen = false
    doorAnimationEnabled = false
    doorsOpen = false
    root.controller.show()
    // The doors swing open right away; nothing waits on audio.
    Qt.callLater(function() {
      if (!root.opened) return
      doorAnimationEnabled = true
      doorsOpen = true
      // Winter: sleigh bells as the present unwraps.
      if (root.winter) { unwrapSound.stop(); unwrapSound.play() }
    })
  }
  function close() {
    launchTimer.stop()
    launching = false
    pendingWeapon = ""
    doorsOpen = false
    root.controller.hide()
  }
  function toggle() { if (root.opened) close(); else open() }
  function playWeaponHover() {
    weaponHoverSound.stop()
    weaponHoverSound.play()
  }
  // The medal a weapon's Fly Hunt best has earned (-1 for none); shown only in Fly Hunt.
  function medalRank(id) {
    var best = mode === "hunt" ? bests[id] : null
    return best ? Rules.medal(id, best.score) : -1
  }
  function toggleHelp() {
    helpOpen = !helpOpen
    cabinetScroll.contentY = 0
  }
  function toggleSound() {
    if (!arena) return
    arena.setSoundMuted(!soundMuted)
    // Turning it back on answers with the hover sound once the audio is up.
    if (!soundMuted) playWeaponHover()
  }
  function choose(id) {
    if (launching) return
    if (arena) {
      arena.targetScreen = panel.screen
      arena.barPosition = bar ? String(bar.position || "top") : "top"
      arena.barThickness = bar ? Number(bar.barSize || 30) : 30
    }
    if (arena && arena.destructionEnabled) {
      // Close the cabinet around the selection so capture preparation feels
      // like an arming sequence instead of an unexplained pause.
      pendingWeapon = id
      launching = true
      doorAnimationEnabled = true
      doorsOpen = false
      launchTimer.restart()
    } else {
      close()
      if (arena) Qt.callLater(function() { arena.arm(id) })
    }
  }
  function switchPanel(direction) {
    if (bar && typeof bar.switchPanelFrom === "function") return bar.switchPanelFrom(barIdentity, direction)
    return false
  }

  component WeaponCard: Rectangle {
    id: card
    required property string weaponId
    required property string title
    required property string subtitle
    required property url artSource
    required property rect artClip
    property var ui
    width: parent ? (parent.width - Style.space(10)) / 2 : Style.space(145)
    // The cabinet scrolls when its contents exceed the display height.
    height: Style.space(94)
    radius: Style.cornerRadius
    color: hover.containsMouse ? Qt.rgba(ui.accent.r, ui.accent.g, ui.accent.b, 0.16) : Qt.rgba(ui.foreground.r, ui.foreground.g, ui.foreground.b, 0.055)
    border.width: 1
    border.color: hover.containsMouse ? ui.accent : Qt.rgba(ui.foreground.r, ui.foreground.g, ui.foreground.b, 0.15)

    Column {
      anchors.centerIn: parent
      spacing: Style.space(5)
      Image {
        visible: card.weaponId !== "lightsaber"
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(card.width - Style.space(24), card.artClip.width * 1.5)
        height: Style.space(40)
        source: card.artSource
        sourceClipRect: card.artClip
        fillMode: Image.PreserveAspectFit
        smooth: false
      }
      Loader {
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(card.width - Style.space(24), 115)
        height: Style.space(40)
        active: card.weaponId === "lightsaber"
        visible: active
        sourceComponent: LightsaberArt {}
      }
      Text {
        anchors.horizontalCenter: parent.horizontalCenter
        text: card.title
        color: card.ui.foreground
        font.family: card.ui.fontFamily
        font.pixelSize: Style.font.body
        font.bold: true
      }
      // In Fly Hunt the card shows the score to beat with this weapon.
      Text {
        readonly property var best: card.ui.mode === "hunt" ? card.ui.bests[card.weaponId] : null
        anchors.horizontalCenter: parent.horizontalCenter
        text: card.ui.mode !== "hunt" ? card.subtitle : best ? "Best " + best.score : "No score yet"
        color: best ? card.ui.accent : Qt.rgba(card.ui.foreground.r, card.ui.foreground.g, card.ui.foreground.b, 0.55)
        font.bold: !!best
        font.family: card.ui.fontFamily
        font.pixelSize: Style.font.caption
      }
    }
    // In Fly Hunt, the medal this weapon's best has earned sits in the corner.
    Medal {
      rank: card.ui.medalRank(card.weaponId)
      visible: rank >= 0
      anchors.left: parent.left; anchors.bottom: parent.bottom
      anchors.margins: Style.space(6)
      width: Style.space(14); height: width
    }
    MouseArea {
      id: hover
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onEntered: card.ui.playWeaponHover()
      onClicked: card.ui.choose(card.weaponId)
    }
  }

  // Tabs and mode buttons hover like the weapon cards: an accent outline and the hover sound.
  component MenuButton: Rectangle {
    id: menuButton
    property var ui
    property bool selected: false
    readonly property bool hovered: menuHover.containsMouse
    signal clicked()
    radius: Style.cornerRadius
    color: selected ? Qt.rgba(ui.accent.r, ui.accent.g, ui.accent.b, 0.22)
      : hovered ? Qt.rgba(ui.accent.r, ui.accent.g, ui.accent.b, 0.16)
      : Qt.rgba(ui.foreground.r, ui.foreground.g, ui.foreground.b, 0.045)
    border.width: selected ? 2 : 1
    border.color: selected || hovered ? ui.accent : Qt.rgba(ui.foreground.r, ui.foreground.g, ui.foreground.b, 0.16)
    MouseArea {
      id: menuHover
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onEntered: menuButton.ui.playWeaponHover()
      onClicked: menuButton.clicked()
    }
  }

  // A quiet icon button: just the glyph, with an outline only on hover.
  component GhostButton: Rectangle {
    id: ghost
    property var ui
    property string glyph
    property bool dim: false
    property int glyphSize: Style.font.body
    signal clicked()
    width: Style.space(26); height: Style.space(26)
    radius: Style.cornerRadius
    color: ghostHover.containsMouse ? Qt.rgba(ui.accent.r, ui.accent.g, ui.accent.b, 0.16) : "transparent"
    border.width: ghostHover.containsMouse ? 1 : 0
    border.color: ui.accent
    Text {
      anchors.centerIn: parent
      text: ghost.glyph
      color: ghostHover.containsMouse ? ghost.ui.foreground
        : Qt.rgba(ghost.ui.foreground.r, ghost.ui.foreground.g, ghost.ui.foreground.b, ghost.dim ? 0.38 : 0.62)
      font.family: ghost.ui.fontFamily
      font.pixelSize: ghost.glyphSize
      font.bold: true
    }
    MouseArea {
      id: ghostHover
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onEntered: ghost.ui.playWeaponHover()
      onClicked: ghost.clicked()
    }
  }

  // One line on the How to play page: a bold key and its explanation.
  component HelpRow: Row {
    property var ui
    property string key
    property string value
    width: parent ? parent.width : 0
    spacing: Style.space(10)
    Text {
      width: Style.space(92)
      text: parent.key
      color: parent.ui.foreground
      font.family: parent.ui.fontFamily; font.pixelSize: Style.font.caption; font.bold: true
    }
    Text {
      width: parent.width - Style.space(102)
      wrapMode: Text.WordWrap
      text: parent.value
      color: Qt.rgba(parent.ui.foreground.r, parent.ui.foreground.g, parent.ui.foreground.b, 0.62)
      font.family: parent.ui.fontFamily; font.pixelSize: Style.font.caption
    }
  }

  component SectionTitle: Text {
    property var ui
    color: Qt.rgba(ui.foreground.r, ui.foreground.g, ui.foreground.b, 0.55)
    font.family: ui.fontFamily
    font.pixelSize: Style.font.caption
    font.bold: true
    font.letterSpacing: 1.5
  }

  component WardrobeDoor: Rectangle {
    id: door
    required property bool leftDoor
    width: parent.width / 2
    height: parent.height
    x: root.doorsOpen ? (leftDoor ? -width : parent.width) : (leftDoor ? 0 : parent.width - width)
    z: 20
    color: leftDoor
      ? Qt.darker(root.accent, 1.55)
      : Qt.darker(root.accent, 1.75)
    border.width: 3
    border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.48)

    Behavior on x {
      enabled: root.doorAnimationEnabled
      NumberAnimation { duration: root.launching ? 260 : 1050; easing.type: Easing.InOutCubic }
    }

    Rectangle {
      visible: !root.winter
      anchors.fill: parent
      anchors.margins: Style.space(10)
      color: "transparent"
      border.width: 2
      border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.30)
      radius: 3
    }

    Repeater {
      model: root.winter ? 0 : 4
      Rectangle {
        required property int index
        x: (index + 1) * door.width / 5
        y: Style.space(13)
        width: 1
        height: door.height - Style.space(26)
        color: index % 2
          ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.16)
          : Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.45)
      }
    }

    Rectangle {
      width: Style.space(10)
      height: Style.space(10)
      radius: width / 2
      visible: !root.winter
      x: door.leftDoor ? door.width - width - Style.space(9) : Style.space(9)
      anchors.verticalCenter: parent.verticalCenter
      color: root.accent
      border.width: 2
      border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.65)
    }

    // Winter: the doors are wrapping paper tied with a gold ribbon. Each door
    // carries half the ribbon and half the bow, so opening the cabinet unwraps it.
    Loader {
      anchors.fill: parent
      active: root.winter
      sourceComponent: Item {
        readonly property real band: Style.space(12)
        Canvas {
          // Faint snowflakes printed on the paper, in the theme's text colour.
          anchors.fill: parent
          anchors.margins: 3
          property color ink: root.foreground
          onInkChanged: requestPaint()
          onWidthChanged: requestPaint()
          onHeightChanged: requestPaint()
          onPaint: {
            var c = getContext("2d"), step = Style.space(22)
            c.reset()
            c.strokeStyle = Qt.rgba(ink.r, ink.g, ink.b, 0.16)
            c.lineWidth = 1.2; c.lineCap = "round"
            for (var row = 0; row * step < height + step; row++) {
              for (var col = 0; col * step < width + step; col++) {
                var cx = col * step + (row % 2 ? step / 2 : 0) + (door.leftDoor ? 0 : step / 4)
                var cy = row * step + step / 2, r = Style.space(row % 2 ? 3 : 4)
                for (var arm = 0; arm < 3; arm++) {
                  var a = arm * Math.PI / 3
                  c.beginPath()
                  c.moveTo(cx - r * Math.cos(a), cy - r * Math.sin(a))
                  c.lineTo(cx + r * Math.cos(a), cy + r * Math.sin(a))
                  c.stroke()
                }
              }
            }
          }
        }
        // Ribbon across the door.
        Rectangle {
          width: parent.width; height: parent.band
          anchors.verticalCenter: parent.verticalCenter
          gradient: Gradient {
            GradientStop { position: 0; color: root.ribbonDark }
            GradientStop { position: 0.45; color: root.ribbonLight }
            GradientStop { position: 1; color: root.ribbonDark }
          }
        }
        // Half of the ribbon down the seam.
        Rectangle {
          x: door.leftDoor ? parent.width - width : 0
          width: parent.band / 2; height: parent.height
          gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: door.leftDoor ? root.ribbonDark : root.ribbonLight }
            GradientStop { position: 1; color: door.leftDoor ? root.ribbonLight : root.ribbonDark }
          }
        }
        // Half of the bow, drawn for the left door and mirrored for the right.
        Canvas {
          id: bow
          width: Style.space(54); height: Style.space(62)
          x: door.leftDoor ? parent.width - width : 0
          y: parent.height / 2 - height * 0.42
          transform: Scale { origin.x: bow.width / 2; xScale: door.leftDoor ? 1 : -1 }
          onWidthChanged: requestPaint()
          onPaint: {
            var c = getContext("2d"), w = width, h = height, cy = h * 0.42
            c.reset()
            c.lineJoin = "round"; c.lineWidth = 1.4
            c.strokeStyle = root.ribbonDark
            // Tail, with a V-notched end.
            c.fillStyle = root.ribbonGold
            c.beginPath()
            c.moveTo(w, cy); c.lineTo(w - w * 0.20, cy)
            c.lineTo(w - w * 0.62, h * 0.96); c.lineTo(w - w * 0.48, h * 0.86)
            c.lineTo(w - w * 0.36, h * 0.99); c.lineTo(w, cy + h * 0.08)
            c.closePath(); c.fill(); c.stroke()
            // Loop.
            var loop = c.createLinearGradient(0, cy - h * 0.3, 0, cy + h * 0.2)
            loop.addColorStop(0, root.ribbonLight); loop.addColorStop(1, root.ribbonGold)
            c.fillStyle = loop
            c.beginPath()
            c.moveTo(w, cy)
            c.bezierCurveTo(w * 0.62, cy - h * 0.46, w * 0.02, cy - h * 0.36, w * 0.06, cy - h * 0.04)
            c.bezierCurveTo(w * 0.08, cy + h * 0.20, w * 0.60, cy + h * 0.16, w, cy)
            c.closePath(); c.fill(); c.stroke()
            // The loop's inside fold.
            c.fillStyle = root.ribbonDark
            c.beginPath()
            c.moveTo(w * 0.92, cy)
            c.bezierCurveTo(w * 0.64, cy - h * 0.20, w * 0.30, cy - h * 0.18, w * 0.26, cy - h * 0.04)
            c.bezierCurveTo(w * 0.40, cy + h * 0.04, w * 0.70, cy + h * 0.04, w * 0.92, cy)
            c.fill()
            // Half of the knot.
            var k = w * 0.20
            c.fillStyle = root.ribbonGold
            c.beginPath()
            c.moveTo(w, cy - h * 0.11)
            c.quadraticCurveTo(w - k, cy - h * 0.12, w - k, cy)
            c.quadraticCurveTo(w - k, cy + h * 0.12, w, cy + h * 0.11)
            c.closePath(); c.fill(); c.stroke()
          }
        }
      }
    }

    MouseArea {
      anchors.fill: parent
      acceptedButtons: Qt.AllButtons
      hoverEnabled: true
      cursorShape: Qt.ArrowCursor
    }
  }

  // Winter: snow lying on top of the cabinet, with a few icicles over the doors.
  component SnowCap: Canvas {
    readonly property real ledge: Style.space(7)
    height: ledge + Style.space(18)
    onWidthChanged: requestPaint()
    onPaint: {
      var c = getContext("2d"), w = width, base = ledge + 5
      c.reset()
      function top(x) {
        var edge = Math.min(1, Math.min(x, w - x) / 14)
        var bump = 3 + 1.6 * Math.sin(x / 23) + 1.2 * Math.sin(x / 9 + 1.3) + 0.7 * Math.sin(x / 5.1 + 2)
        return ledge + 1 - bump * edge * edge
      }
      // Icicles first, so the snow covers their roots.
      var icicles = [[0.08, 9], [0.17, 5], [0.29, 12], [0.41, 6], [0.56, 10], [0.68, 5], [0.79, 13], [0.91, 7]]
      for (var i = 0; i < icicles.length; i++) {
        var x = icicles[i][0] * w, len = Style.space(icicles[i][1])
        var g = c.createLinearGradient(0, base, 0, base + len)
        g.addColorStop(0, "rgba(236, 245, 255, 0.95)"); g.addColorStop(1, "rgba(200, 225, 255, 0.35)")
        c.fillStyle = g
        c.beginPath(); c.moveTo(x - 3, base - 1); c.lineTo(x + 3, base - 1); c.lineTo(x + 0.4, base + len); c.closePath(); c.fill()
      }
      // Soft shadow line, then the drift itself.
      c.fillStyle = "rgba(150, 170, 200, 0.55)"
      c.beginPath(); c.moveTo(1, base - 1)
      for (var sx = 1; sx <= w - 1; sx += 2) c.lineTo(sx, base + 1.5 + 0.8 * Math.sin(sx / 7))
      c.lineTo(w - 1, base - 1); c.closePath(); c.fill()
      var snow = c.createLinearGradient(0, ledge - 6, 0, base)
      snow.addColorStop(0, "#ffffff"); snow.addColorStop(1, "#dfe8f4")
      c.fillStyle = snow
      c.beginPath(); c.moveTo(0, base)
      for (var tx = 0; tx <= w; tx += 2) c.lineTo(tx, top(tx))
      c.lineTo(w, base); c.closePath(); c.fill()
    }
  }

  Timer {
    id: launchTimer
    interval: 280
    repeat: false
    onTriggered: {
      var id = root.pendingWeapon
      root.pendingWeapon = ""
      root.launching = false
      root.controller.hide()
      if (root.arena) Qt.callLater(function() { root.arena.arm(id) })
    }
  }

  RemoteSound {
    audio: root.arena ? root.arena.audio : null
    id: unwrapSound
    source: Qt.resolvedUrl("sounds/drawer-jingle.wav")
    volume: 0.3
  }

  RemoteSound {
    audio: root.arena ? root.arena.audio : null
    id: weaponHoverSound
    source: Qt.resolvedUrl("sounds/weapon-hover.wav")
    volume: 0.22
  }

  KeyboardPanel {
    id: panel
    anchorItem: root.anchorItem
    owner: root.barIdentity
    bar: root.bar
    open: root.opened
    focusTarget: keyCatcher
    contentWidth: panel.fittedContentWidth(Style.space(340))
    contentHeight: panel.fittedContentHeight(content.implicitHeight)

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      // Esc leaves the How to play page first.
      onCloseRequested: root.helpOpen ? root.toggleHelp() : root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }

      Item {
        id: snowfall
        anchors.fill: parent
        visible: root.winter
        // One shared clock; every flake loops a whole number of times per minute,
        // so the loop is seamless.
        property real clock: 0
        NumberAnimation on clock { from: 0; to: 1; duration: 60000; loops: Animation.Infinite; running: root.winter && root.opened }
        Repeater {
          model: root.winter ? 18 : 0
          Rectangle {
            required property int index
            readonly property real seed: ((index * 37) % 18) / 18 + index * 0.013
            readonly property int speed: 4 + index % 5
            width: 2 + index % 3; height: width; radius: width / 2
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.16 + 0.08 * (index % 3))
            x: ((seed * 1.7) % 1) * snowfall.width + Style.space(6) * Math.sin(2 * Math.PI * (snowfall.clock * 3 + seed))
            y: ((snowfall.clock * speed + seed) % 1) * (snowfall.height + 20) - 10
          }
        }
      }

      Flickable {
        id: cabinetScroll
        anchors.fill: parent
        contentWidth: width
        contentHeight: content.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
          id: content
          width: parent.width
          spacing: Style.space(12)
          // Header, left-aligned like the sections: the title and tagline on the
          // left, the quiet How to play and sound icons on the title's line.
          Item {
            width: parent.width
            height: Math.max(headerText.implicitHeight, headerIcons.y + headerIcons.height)
            Column {
              id: headerText
              anchors.left: parent.left
              anchors.right: headerIcons.left
              anchors.rightMargin: Style.space(8)
              spacing: Style.space(2)
              topPadding: root.winter ? Style.space(9) : 0
              Text {
                id: title
                text: root.helpOpen ? "HOW TO PLAY" : "BLOW OFF SOME STEAM"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.heading
                font.bold: true
                font.letterSpacing: 1.5
                SantaHat {
                  visible: root.winter && !root.helpOpen
                  width: Math.round(title.font.pixelSize * 1.25); height: Math.round(title.font.pixelSize * 1.0)
                  x: -width * 0.22; y: title.height * 0.30 - height
                  rotation: -16
                }
              }
              // The tagline never changes; each section says what to do in it.
              Text {
                visible: !root.helpOpen
                text: root.winter ? "Stress relief, now with\nSanta hats and sleigh bells" : "Stress relief, now with\nrockets and lightsabers"
                color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.55)
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
            }
            Row {
              id: headerIcons
              anchors.right: parent.right
              // Centred on the title, but never above the scroll area's top edge,
              // which would clip the hover outline.
              y: Math.max(1, title.y + (title.height - height) / 2)
              spacing: Style.space(2)
              // How to play; ← once it is open.
              GhostButton {
                id: helpButton
                ui: root
                glyph: root.helpOpen ? "←" : "?"
                Accessible.name: root.helpOpen ? "Back" : "How to play"
                onClicked: root.toggleHelp()
              }
              // Sound on/off; remembered between sessions.
              GhostButton {
                id: soundButton
                objectName: "soundButton"
                ui: root
                glyph: root.soundMuted ? "󰖁" : "󰕾"
                dim: root.soundMuted
                glyphSize: Style.font.heading
                Accessible.name: root.soundMuted ? "Turn sound on" : "Mute sound"
                onClicked: root.toggleSound()
              }
            }
          }
          // The main page: tabs, game modes and the armory (or the high scores).
          Column {
            width: parent.width
            spacing: Style.space(12)
            visible: !root.helpOpen
            Row {
              width: parent.width; spacing: Style.space(8)
              Repeater {
                model: ["Play", "High scores"]
                delegate: MenuButton {
                  required property int index
                  required property string modelData
                  ui: root
                  selected: root.recordsTab === (index === 1)
                  width: (parent.width - Style.space(8)) / 2; height: Style.space(32)
                  onClicked: { root.recordsTab = index === 1; cabinetScroll.contentY = 0 }
                  Text { anchors.centerIn: parent; text: modelData; color: root.foreground; font.family: root.fontFamily; font.pixelSize: Style.font.caption }
                }
              }
            }
            SectionTitle { ui: root; text: "BEST FLY HUNT PER WEAPON"; visible: root.recordsTab }
            // One row per weapon; the full history stays in the records file.
            Column {
              id: highScores
              width: parent.width; spacing: Style.space(6); visible: root.recordsTab
              Text {
                width: parent.width; wrapMode: Text.WordWrap
                visible: !!(root.arena && root.arena.flyRecords.error)
                text: visible ? root.arena.flyRecords.error : ""
                color: Color.urgent; font.family: root.fontFamily; font.pixelSize: Style.font.caption
              }
              Repeater {
                // Highest score first; weapons without a completed hunt keep case order below.
                model: root.weaponTitles.slice().sort(function(a, b) {
                  var sa = root.bests[a.id] ? root.bests[a.id].score : -1
                  var sb = root.bests[b.id] ? root.bests[b.id].score : -1
                  return sb - sa || root.weaponTitles.indexOf(a) - root.weaponTitles.indexOf(b)
                })
                delegate: Rectangle {
                  id: scoreRow
                  required property var modelData
                  required property int index
                  readonly property var best: root.bests[modelData.id] || null
                  readonly property bool champion: !!best && index === 0
                  width: parent.width; height: Style.space(44)
                  radius: Style.cornerRadius
                  color: champion ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.14) : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.05)
                  border.width: 1
                  border.color: champion ? root.accent : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.12)
                  Column {
                    anchors.left: parent.left; anchors.leftMargin: Style.space(10)
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: scoreRow.modelData.title; color: root.foreground; font.family: root.fontFamily; font.pixelSize: Style.font.caption; font.bold: true }
                    Text {
                      text: scoreRow.best ? scoreRow.best.kills + " flies · " + new Date(scoreRow.best.date).toLocaleDateString(Qt.locale(), Locale.ShortFormat) : "No completed hunt yet"
                      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.5)
                      font.family: root.fontFamily; font.pixelSize: Math.min(Style.font.caption, Math.max(9, Style.font.caption - 2))
                    }
                  }
                  Text {
                    anchors.right: parent.right; anchors.rightMargin: Style.space(10)
                    anchors.verticalCenter: parent.verticalCenter
                    text: scoreRow.best ? scoreRow.best.score : "—"
                    color: scoreRow.best ? root.accent : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.35)
                    font.family: root.fontFamily; font.pixelSize: Style.font.heading; font.bold: true
                  }
                }
              }
            }
            SectionTitle { ui: root; text: "GAME MODE"; visible: !root.recordsTab }
            // One game mode at a time, chosen before the weapon.
            Grid {
              id: modeGrid
              visible: !root.recordsTab
              width: parent.width
              columns: 2; spacing: Style.space(8)
              Repeater {
                model: root.modes
                delegate: MenuButton {
                  id: modeButton
                  required property var modelData
                  ui: root
                  selected: root.mode === modelData.id
                  width: (modeGrid.width - modeGrid.spacing) / 2; height: Style.space(42)
                  onClicked: if (root.arena) root.arena.setMode(modelData.id)
                  Column {
                    anchors.centerIn: parent
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: modeButton.modelData.label; color: modeButton.selected ? root.accent : root.foreground; font.family: root.fontFamily; font.pixelSize: Style.font.caption; font.bold: true }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: modeButton.modelData.detail; color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.5); font.family: root.fontFamily; font.pixelSize: Math.min(Style.font.caption, Math.max(9, Style.font.caption - 2)) }
                  }
                }
              }
            }
            Row {
              visible: !root.recordsTab
              spacing: Style.space(6)
              SectionTitle { ui: root; text: "ARMORY" }
              Text {
                anchors.baseline: parent.children[0].baseline
                text: "· " + (root.mode === "hunt" ? "pick one to hunt with" : "pick your troublemaker")
                color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.42)
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
            }
            Item {
              id: wardrobe
              visible: !root.recordsTab
              width: parent.width
              height: weaponGrid.implicitHeight + Style.space(20)

              Rectangle {
                anchors.fill: parent
                color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.045)
                border.width: 4
                border.color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.42)
                radius: 5
              }

              // The doors slide out of this clipped doorway; the snow sits outside it.
              Item {
              anchors.fill: parent
              clip: true
              Column {
                id: weaponGrid
                anchors.fill: parent
                anchors.margins: Style.space(10)
                spacing: Style.space(8)

                Row {
                  width: parent.width
                  spacing: Style.space(10)
                  WeaponCard { ui: root; weaponId: "glock"; title: "GLOCK P80"; subtitle: "quick single shots"; artSource: Qt.resolvedUrl("assets/glock-p80.png"); artClip: Qt.rect(18, 8, 30, 20) }
                  WeaponCard { ui: root; weaponId: "revolver"; title: "COLT 45"; subtitle: "punches through"; artSource: Qt.resolvedUrl("assets/revolver-colt45.png"); artClip: Qt.rect(2, 11, 45, 18) }
                }
                Row {
                  width: parent.width
                  spacing: Style.space(10)
                  WeaponCard { ui: root; weaponId: "ak47"; title: "AK-47"; subtitle: "full auto, climbs"; artSource: Qt.resolvedUrl("assets/ak47.png"); artClip: Qt.rect(3, 5, 76, 22) }
                  WeaponCard { ui: root; weaponId: "mp5a3"; title: "MP5A3"; subtitle: "3-round bursts"; artSource: Qt.resolvedUrl("assets/mp5a3.png"); artClip: Qt.rect(3, 3, 57, 27) }
                }
                Row {
                  width: parent.width
                  spacing: Style.space(10)
                  WeaponCard { ui: root; weaponId: "bazooka"; title: "M20"; subtitle: "boom + shockwave"; artSource: Qt.resolvedUrl("assets/bazooka-m20.png"); artClip: Qt.rect(3, 7, 112, 24) }
                  WeaponCard { ui: root; weaponId: "lightsaber"; title: "LIGHTSABER"; subtitle: "hold to ignite"; artSource: ""; artClip: Qt.rect(0, 0, 96, 24) }
                }
              }

              WardrobeDoor { leftDoor: true }
              WardrobeDoor { leftDoor: false }
              }

              Rectangle {
                anchors.fill: parent
                z: 30
                color: "transparent"
                border.width: 4
                border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.34)
                radius: 5
              }
              Loader {
                active: root.winter
                z: 40
                width: parent.width
                y: -Style.space(7)
                sourceComponent: SnowCap { width: wardrobe.width }
              }
            }
            Text {
              anchors.horizontalCenter: parent.horizontalCenter
              text: root.recordsTab ? "Saved on this device · completed rounds only" : "Esc or right-click the bar icon to holster"
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.42)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }
          }
          // How to play: the controls and the game modes.
          Column {
            objectName: "helpPage"
            width: parent.width
            spacing: Style.space(8)
            visible: root.helpOpen
            SectionTitle { ui: root; text: "CONTROLS" }
            HelpRow { ui: root; key: "Left click"; value: "Fire. Hold the AK for full auto; hold the saber to light it, then move to cut." }
            HelpRow { ui: root; key: "Right click"; value: "Spin your weapon." }
            HelpRow { ui: root; key: "Middle · Q"; value: "Hold for the weapon wheel; 1–6 picks too. Not in Fly Hunt." }
            HelpRow { ui: root; key: "Esc"; value: "Holster. Right-clicking the bar icon does too." }
            SectionTitle { ui: root; text: "GAME MODES"; topPadding: Style.space(6) }
            HelpRow { ui: root; key: "Free play"; value: "No goal. Just steam." }
            HelpRow { ui: root; key: "Targets"; value: "Hit the roaming bullseye." }
            HelpRow { ui: root; key: "Fly Hunt"; value: "40 seconds, one weapon. Quick kills build a ×5 combo, golden flies are worth ×3, and time's up ends in bullet time. Each weapon has its own bronze-to-platinum medal scores." + (root.winter ? " Until early January the flies wear Santa hats, the snow piles up as they fall, and the round plays to Jingle Bells." : "") }
            HelpRow { ui: root; key: "Destruction"; value: "Shoot, slice and blow up a frozen snapshot of your desktop." }
            Text {
              anchors.horizontalCenter: parent.horizontalCenter
              topPadding: Style.space(6)
              text: "Esc or ← to go back"
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.42)
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }
          }
        }
      }
    }
  }
}
