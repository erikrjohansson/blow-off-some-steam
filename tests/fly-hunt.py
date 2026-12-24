#!/usr/bin/env python3
"""Isolated QML round lifecycle and records persistence checks; no desktop/audio use."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="steam-fly-test-") as folder:
    base = Path(folder)
    runtime = base / "runtime"
    runtime.mkdir(mode=0o700)
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), XDG_STATE_HOME=str(base / "state"),
               QT_QPA_PLATFORM="offscreen", QT_QPA_PLATFORMTHEME="basic", QT_QUICK_CONTROLS_STYLE="Basic")
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    preamble = f'import QtQuick\nimport Quickshell\nimport "{ROOT.as_uri()}" as Steam\n'

    def run(source, marker):
        (base / "shell.qml").write_text(preamble + source)
        try:
            process = subprocess.run(["/usr/bin/qs", "-p", str(base), "--no-color"], env=env,
                                     capture_output=True, text=True, timeout=12)
        except subprocess.TimeoutExpired as timeout:
            # A failed check throws inside a timer and the shell keeps running; show why.
            raise AssertionError(str(timeout.stdout or "") + str(timeout.stderr or "")) from None
        log = process.stdout + process.stderr
        assert process.returncode == 0 and marker in log, log
        assert not any(word in log for word in ["ReferenceError", "TypeError", "Failed to load configuration"]), log

    run('''ShellRoot {
      Steam.FlyRecords { id: records }
      Item {
        id: fake
        property bool armed: false
        property var audio: null
        property color accent: "#55ddbb"
        property color foreground: "#e0e0e0"
        property color background: "#101315"
        property color muted: "#707880"
        property color urgent: "#a55555"
        property string fontFamily: "monospace"
        property int cornerRadius: 0
        property string weapon: "glock"
        property bool saberHeld: false
        function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha) }
        property var flyRecords: records
        property int clears: 0
        function clearRoundEffects() { clears++ }
        function weaponNames(ids) { return ids.join(" · ") }
        function holster() {}
      }
      Steam.BugHuntLayer { id: hunt; width: 1280; height: 720; arena: fake }
      function check(ok, message) { if (!ok) throw new Error(message) }
      Timer {
        interval: 250; running: true
        onTriggered: {
          check(records.ready, "records loaded")
          check(hunt.briefing && !hunt.countingDown && !hunt.acceptHits(), "a new hunt opens on the briefing")
          hunt.startCountdown()
          check(!hunt.briefing && hunt.countingDown && !hunt.acceptHits(), "countdown refuses hits")
          hunt.countingDown = false
          check(hunt.round.weapon === "glock", "round belongs to the armed weapon")
          hunt.recordKill(100, 100, "projectile"); hunt.recordKill(200, 100, "projectile")
          check(hunt.score === 300 && hunt.bestCombo === 2, "QML scoring")
          check(hunt.hitStop > 0 && hunt.trauma > 0, "kills cause hit-stop and shake")
          // One rocket blast catching every fly counts as a single multi-kill.
          var grouped = []
          for (var f = 0; f < hunt.children.length; f++) if (typeof hunt.children[f].spawn === "function") grouped.push(hunt.children[f])
          for (var g = 0; g < grouped.length; g++) { grouped[g].spawn(); grouped[g].x = 600 + g * 20; grouped[g].y = 400 }
          hunt.hitBlast(630, 400, 180)
          check(hunt.kills === 6 && hunt.burstCount === 4, "blast is one multi-kill")
          check(hunt.hitStop >= 0.12, "a quad kill holds the hit-stop longer")
          var drops = 0
          for (var d = 0; d < hunt.children.length; d++) if (typeof hunt.children[d].start === "function" && hunt.children[d].active && hunt.children[d].life) drops++
          check(drops > 0, "kills spray drops")
          hunt.round.deadline = Date.now() + 80
          expired.start()
        }
      }
      Timer {
        id: expired; interval: 200
        onTriggered: {
          check(hunt.lastShot && !hunt.ending && !hunt.finished && hunt.secondsLeft === 0 && hunt.timeScale < 1, "time's up turns into bullet time")
          check(records.records.length === 0 && !hunt.finalKill && hunt.acceptHits(), "bullet time still takes shots and saves nothing yet")
          // The combo (×5) was alive at the buzzer, so the final kill scores 500.
          var fly = null
          for (var f = 0; f < hunt.children.length; f++) if (typeof hunt.children[f].spawn === "function") { fly = hunt.children[f]; break }
          fly.spawn(); fly.x = 900; fly.y = 500
          check(hunt.hitProjectile(850, 500, 950, 500, 4), "a shot in bullet time hits")
          check(hunt.finalKill && hunt.score === 2500 && hunt.kills === 7, "the final kill scores at the held combo: " + hunt.score)
          slowed.start()
        }
      }
      Timer {
        id: slowed; interval: 2100
        onTriggered: {
          check(hunt.finished && !hunt.ending && !hunt.lastShot && hunt.timeScale === 1 && hunt.secondsLeft === 0, "bullet time ended in the results")
          check(records.records.length === 1, "saved when bullet time ends")
          check(Math.round(hunt.hudScore) === hunt.score, "the HUD score counted up to the total")
          check(hunt.medal === -1 && hunt.nextMedal.name === "Bronze" && hunt.nextMedal.score === 4000, "2000 with the Glock earns no medal yet")
          hunt.finishRound()
          check(records.records.length === 1, "saved exactly once")
          check(hunt.personalBest && !hunt.revealed, "first round is a best, revealed after the count-up")
          revealed.start()
        }
      }
      Timer {
        id: revealed; interval: 2200
        onTriggered: {
          check(hunt.revealed && Math.round(hunt.shownScore) === hunt.score, "score counted up")
          check(hunt.confettiFlying, "a new best launches confetti")
          check(!hunt.hitProjectile(0, 0, 1280, 720, 1000), "late projectile rejected")
          hunt.hitBlast(640, 360, 2000)
          check(hunt.score === 2500, "late blast rejected")
          hunt.restart()
          check(!hunt.finished && hunt.score === 0 && hunt.secondsLeft === 40 && fake.clears === 1, "replay reset")
          check(hunt.round.weapon === "glock" && hunt.bestCombo === 0, "replay keeps the weapon and resets stats")
          check(hunt.countingDown && !hunt.briefing, "replay skips the briefing and counts down")
          // An abandoned second round must not create a record.
          hunt.recordKill(100, 100, "projectile")
          done.start()
        }
      }
      Timer { id: done; interval: 250; onTriggered: { console.log("ROUND_OK"); Qt.quit() } }
    }''', "ROUND_OK")
    saved = json.loads((base / "state/blow-off-some-steam/fly-records.json").read_text())
    assert len(saved["records"]) == 1, saved
    record = saved["records"][0]
    assert (record["score"], record["kills"], record["bestCombo"], record["weapon"], record["weapons"], record["seconds"]) == (2500, 7, 5, "glock", ["glock"], 40), record
    run('''ShellRoot {
      Steam.FlyRecords { id: records }
      Timer { interval: 300; running: true; onTriggered: {
        if (!records.ready || records.records.length !== 1 || records.bests.glock.score !== 2500)
          throw new Error("Records failed to survive restart")
        console.log("RELOAD_OK"); Qt.quit()
      } }
    }''', "RELOAD_OK")
    # Two monitors, two copies: a round from either keeps the other's, and a
    # mute on one reaches the other.
    run('''ShellRoot {
      Steam.FlyRecords { id: left }
      Steam.FlyRecords { id: right }
      Steam.Preferences { id: leftSettings }
      Steam.Preferences { id: rightSettings }
      function check(ok, message) { if (!ok) throw new Error(message) }
      function round(weapon, score) {
        return { score: score, kills: 5, bestCombo: 2, weapons: [weapon], weapon: weapon, seconds: 40, date: new Date().toISOString() }
      }
      Timer { interval: 300; running: true; onTriggered: {
        check(left.ready && right.ready && leftSettings.ready && rightSettings.ready, "all loaded")
        left.add(round("ak47", 9000))
        check(left.bests.ak47.score === 9000, "shown at once")
        leftSettings.setMuted(true)
        second.start()
      } }
      Timer { id: second; interval: 500; onTriggered: {
        check(right.bests.ak47 && right.bests.ak47.score === 9000, "the other monitor sees the round")
        check(rightSettings.muted, "the other monitor is muted")
        right.add(round("mp5a3", 100)); left.add(round("revolver", 200))
        last.start()
      } }
      Timer { id: last; interval: 700; onTriggered: {
        check(left.records.length === 4 && right.records.length === 4, "both hold every round once: " + left.records.length + "/" + right.records.length)
        console.log("MONITORS_OK"); Qt.quit()
      } }
    }''', "MONITORS_OK")
    records_file = base / "state/blow-off-some-steam/fly-records.json"
    assert sorted(r["score"] for r in json.loads(records_file.read_text())["records"]) == [100, 200, 2500, 9000]
    records_file.write_text(json.dumps(saved))
    # No kill in bullet time: it times out into the results and still saves the round.
    run('''ShellRoot {
      Steam.FlyRecords { id: records }
      Item {
        id: fake
        property bool armed: false
        property var audio: null
        property color accent: "#55ddbb"
        property color foreground: "#e0e0e0"
        property color background: "#101315"
        property color muted: "#707880"
        property color urgent: "#a55555"
        property string fontFamily: "monospace"
        property int cornerRadius: 0
        property string weapon: "glock"
        function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha) }
        property var flyRecords: records
        function clearRoundEffects() {}
        function weaponNames(ids) { return ids.join(" · ") }
        function holster() {}
      }
      Steam.BugHuntLayer { id: hunt; width: 1280; height: 720; arena: fake }
      function check(ok, message) { if (!ok) throw new Error(message) }
      Timer { interval: 250; running: true; onTriggered: {
        hunt.startCountdown(); hunt.countingDown = false
        hunt.recordKill(100, 100, "projectile")
        hunt.round.deadline = Date.now() + 50
        late.start()
      } }
      Timer { id: late; interval: 4900; onTriggered: {
        check(hunt.finished && !hunt.finalKill && hunt.score === 100, "bullet time without a kill times out into the results")
        check(records.records.length === 2, "the timed-out round is saved")
        console.log("TIMEOUT_OK"); Qt.quit()
      } }
    }''', "TIMEOUT_OK")
    # Waiting on the briefing card longer than a round must not run the round.
    run('''ShellRoot {
      Steam.FlyRecords { id: records }
      Item {
        id: fake
        property bool armed: false
        property var audio: null
        property color accent: "#55ddbb"
        property color foreground: "#e0e0e0"
        property color background: "#101315"
        property color muted: "#707880"
        property color urgent: "#a55555"
        property string fontFamily: "monospace"
        property int cornerRadius: 0
        property string weapon: "glock"
        function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha) }
        property var flyRecords: records
        function clearRoundEffects() {}
        function weaponNames(ids) { return ids.join(" · ") }
        function holster() {}
      }
      Steam.BugHuntLayer { id: hunt; width: 1280; height: 720; arena: fake }
      property int savedBefore: 0
      function check(ok, message) { if (!ok) throw new Error(message) }
      Timer { interval: 250; running: true; onTriggered: {
        check(hunt.briefing && records.ready, "opens on the briefing")
        savedBefore = records.records.length
        // As if the card had been up for the whole 40 s.
        hunt.round.deadline = Date.now() - 1
        waited.start()
      } }
      Timer { id: waited; interval: 300; onTriggered: {
        check(!hunt.lastShot && !hunt.ending && !hunt.finished && hunt.secondsLeft === 40, "the clock waits on the briefing: " + hunt.secondsLeft)
        check(records.records.length === savedBefore, "nothing saved from the briefing")
        hunt.startCountdown()
        started.start()
      } }
      Timer { id: started; interval: 2300; onTriggered: {
        check(!hunt.countingDown && !hunt.lastShot && hunt.acceptHits() && hunt.round.deadline - Date.now() > 35000, "GO starts a full round")
        console.log("BRIEFING_OK"); Qt.quit()
      } }
    }''', "BRIEFING_OK")
    # Winter edition: a kill knocks the Santa hat off; it pops up, then falls into the snowdrift.
    run('''ShellRoot {
      Steam.FlyRecords { id: records }
      Item {
        id: fake
        property bool armed: false
        property var audio: null
        property color accent: "#55ddbb"
        property color foreground: "#e0e0e0"
        property color background: "#101315"
        property color muted: "#707880"
        property color urgent: "#a55555"
        property string fontFamily: "monospace"
        property int cornerRadius: 0
        property string weapon: "glock"
        function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha) }
        property var flyRecords: records
        function clearRoundEffects() {}
        function weaponNames(ids) { return ids.join(" · ") }
        function holster() {}
      }
      Steam.BugHuntLayer { id: hunt; width: 1280; height: 720; arena: fake }
      function check(ok, message) { if (!ok) throw new Error(message) }
      function hats() { return hunt.children.filter(function(item) { return item.objectName === "fallingHat" }) }
      Timer { interval: 250; running: true; onTriggered: {
        if (!hunt.winter) { console.log("HAT_OK"); Qt.quit(); return }
        check(hats().length === 8 && hats().every(function(h) { return !h.active }), "eight hats waiting")
        hunt.shatter({ x: 600, y: 400, facingLeft: false, golden: false, frame: function() { return 0 } }, "shot", 1, 0)
        var hat = hats().filter(function(h) { return h.active })[0]
        check(!!hat, "a kill knocks a hat off")
        var startY = hat.y
        for (var i = 0; i < 12; i++) hat.advance(0.02)
        check(hat.y < startY, "the hat pops up first: " + startY + " -> " + hat.y)
        for (var j = 0; j < 40; j++) hat.advance(0.02)
        check(hat.y > startY, "then it falls")
        var mirror = hat.children[0].transform[0].xScale
        check(isFinite(mirror) && Math.abs(mirror) === 1, "the flying hat is drawn mirrored, not scaled to NaN: " + mirror)
        for (var k = 0; k < 300 && hat.active; k++) hat.advance(0.02)
        check(!hat.active, "and is gone once it lands")
        check(hunt.drifted.some(function(d) { return d.hat }), "landing in the snowdrift, not fading in mid-air")
        console.log("HAT_OK"); Qt.quit()
      } }
    }''', "HAT_OK")
print("QML round timer, bullet-time final kill and timeout, late hits, replay, abandoned round, records reload and the winter hat passed.")
