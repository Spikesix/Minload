.pragma library
// Times people type ("90", "1:30", "1:02:03.5"). Mirrors minload/core/timecode.py; the backend checks again.

// Seconds, null for an empty field, NaN for something that is not a time.
function parse(text) {
    var t = String(text === undefined || text === null ? "" : text).trim()
    if (!t.length) return null
    var m = /^(?:(\d+):)?(?:(\d+):)?(\d+(?:[.,]\d+)?)$/.exec(t)
    if (!m) return NaN
    var a = m[1], b = m[2], s = parseFloat(m[3].replace(",", ".")), h = 0, mn = 0
    if (b !== undefined) { h = parseInt(a, 10); mn = parseInt(b, 10) }
    else if (a !== undefined) mn = parseInt(a, 10)
    if ((a !== undefined && s >= 60) || (b !== undefined && mn >= 60)) return NaN
    return h * 3600 + mn * 60 + s
}

function clock(seconds) {
    var n = Math.max(0, seconds || 0), whole = Math.floor(n), frac = n - whole
    var h = Math.floor(whole / 3600), m = Math.floor(whole % 3600 / 60), s = whole % 60
    var tail = (s < 10 ? "0" : "") + s + (frac >= .05 ? frac.toFixed(1).slice(1) : "")
    return h ? h + ":" + (m < 10 ? "0" : "") + m + ":" + tail : m + ":" + tail
}

// "" when the pair is fine, otherwise one sentence saying what to fix.
function problem(start, end, length, what) {
    if (isNaN(start)) return "The start is not a time. Use seconds, m:ss or h:mm:ss."
    if (isNaN(end)) return "The end is not a time. Use seconds, m:ss or h:mm:ss."
    if (start !== null && end !== null && end <= start) return "The end must come after the start."
    if (length > 0 && start !== null && start >= length) return "The start is past the end of the " + what + " (" + clock(length) + ")."
    return ""
}
