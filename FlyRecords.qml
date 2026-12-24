import QtQuick
import Quickshell
import Quickshell.Io
import "FlyRound.js" as Rules

Item {
  id: root
  visible: false
  property var records: []
  // Best completed round per weapon id, for the weapon cards and high scores.
  readonly property var bests: Rules.bests(records)
  // The rounds played here since the shell started.
  property var added: []
  property bool unsaved: false
  property bool ready: false
  property string error: ""
  readonly property string stateRoot: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/blow-off-some-steam"
  // Every monitor's bar has its own copy of this list, so a new round is added
  // to what the file holds now, never to what it held when the shell started,
  // and a round saved by another monitor shows up here too. If two monitors
  // save at once, the one whose round is missing from the file adds it again.
  function load(content) {
    var saved = null
    if (content.length) {
      try { saved = Rules.restore(content) }
      catch (e) { error = "Saved records could not be read." }
    }
    // A file that has gone or broken since keeps the list in memory.
    records = Rules.merged(saved || records, added)
    ready = true
    if (unsaved || (saved && JSON.stringify(records) !== JSON.stringify(Rules.merged(saved, [])))) flush()
    unsaved = false
  }
  function add(record) {
    records = Rules.merged(records, [record])
    added = added.concat([record])
    unsaved = true
    if (ready) refresh()
  }
  // Reads the file again, after checking its size again.
  property bool refreshAgain: false
  function refresh() {
    if (sizeCheck.running) refreshAgain = true
    else sizeCheck.running = true
  }
  function flush() {
    // No path: the saved file was too large to read, so it is left alone.
    if (ready && file.path.length) file.setText(JSON.stringify({ version: 1, records: records }) + "\n")
  }
  readonly property string recordsPath: stateRoot + "/fly-records.json"
  // A normal file is a few kilobytes (the top 20 per weapon). One far bigger
  // is not read into the shell, nor overwritten, in case it matters to someone.
  readonly property int maximumBytes: 1048576
  // Same cleared, fixed environment as the other desktop helpers.
  DesktopProcess {
    id: directory
    command: ["/usr/bin/mkdir", "-p", "--", root.stateRoot]
    onExited: function(code) {
      if (code === 0) sizeCheck.running = true
      else root.error = "Records cannot be saved on this device."
    }
  }
  DesktopProcess {
    id: sizeCheck
    command: ["/usr/bin/stat", "-L", "-c", "%s", "--", root.recordsPath]
    stdout: StdioCollector { id: size; waitForEnd: true }
    onExited: function(code) {
      if (root.refreshAgain) {
        root.refreshAgain = false
        sizeCheck.running = true
        return
      }
      // No file yet (stat fails) is fine: FileView starts a new one.
      if (code === 0 && !(Number(size.text.trim()) <= root.maximumBytes)) {
        root.error = "Saved records are too large to read: " + root.recordsPath
        file.path = ""
        root.load("")
      } else if (file.path === root.recordsPath) file.reload()
      else file.path = root.recordsPath
    }
  }
  FileView {
    id: file
    path: ""
    atomicWrites: true
    printErrors: false
    watchChanges: true
    onFileChanged: root.refresh()
    onLoaded: root.load(text())
    onLoadFailed: { if (path.length) root.load("") }
    onSaveFailed: root.error = "Records could not be saved."
  }
  Component.onCompleted: directory.running = true
}
