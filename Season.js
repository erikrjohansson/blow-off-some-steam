.pragma library
// The holiday edition: Santa hats, snow, gift-wrapped cabinet and sleigh-bell music.
// It switches itself off on 8 January 2027 even if the January release (which
// removes the season code) is late; read once when the shell loads the plugin.
var winter = Date.now() < new Date(2027, 0, 8).getTime()
