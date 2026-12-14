# RetroBuds - Samsung Galaxy Buds control for S60 3rd Edition (Python 2.2).
# Protocol from timschneeb/GalaxyBudsClient (framing FD..DD, CRC16-XMODEM).
import appuifw
import e32
import os
import math
import graphics
import key_codes
from socket import socket, AF_BT, SOCK_STREAM, BTPROTO_RFCOMM, bt_discover
try:
    from socket import set_security, AUTH, ENCRYPT
except:
    set_security = None

VERSION = u"0.11.1"
LOG = "E:\\retrobuds_log.txt"

MSG_STATUS = 96
MSG_EXT = 97
MSG_GET_ALL = 38
MSG_NC = 120
MSG_EQ = 134
MSG_FIND_ON = 160
MSG_FIND_OFF = 161

NC_NAMES = [u"Off", u"Noise cancelling", u"Ambient sound", u"Adaptive"]
EQ_SUBS = [u"Default", u"Deep lows", u"Soft highs", u"Punchy", u"Vocals", u"Bright"]
EQ_NAMES = [u"Balanced", u"Bass boost", u"Smooth", u"Dynamic", u"Clear", u"Treble boost"]
import imp
btscan = None
try:
    # PyS60 2.0: its import hook finds kf_btscan_<uid>.pyd from white-list.cfg
    import btscan
except:
    btscan = None
for _m in ("btscan", "btscan_fp1"):
    if btscan is not None:
        break
    for _d in ("c", "e"):
        try:
            btscan = imp.load_dynamic(_m, _d + ":\\sys\\bin\\" + _m + ".pyd")
            break
        except:
            btscan = None
    if btscan is not None:
        break
# Big touch screen (808: 360x640) = no d-pad. PyS60 1.4.5 has no canvas touch
# events, so touch phones use the native (tappable) menu and popup lists.
try:
    import sysinfo
    TOUCH = max(sysinfo.display_pixels()) >= 640
except:
    TOUCH = 0
try:
    # PyS60 1.9.x/2.0 only (absent on 1.4.5)
    if appuifw.touch_enabled():
        TOUCH = 1
except:
    pass
DEBUG_EV = 0
CFG = "C:\\Data\\retrobuds.cfg"
MSG_VOICE = 122
MSG_SEAMLESS = 175
MSG_DTAP = 149
MSG_AMPLIFY = 126
MSG_LOCK = 144
MSG_TOUCHOPT = 146
MSG_HOLD_CYCLE = 121
MSG_NR_LEVEL = 131
MSG_AMB_VOL = 132
MSG_VDUR = 123
MSG_ANC1 = 111
MSG_CALLPATH = 110
MSG_SIDETONE = 139
MSG_SYNC = 133


def log(m):
    for p in [LOG, "C:\\Data\\retrobuds_log.txt"]:
        try:
            f = open(p, "a")
            f.write(m + "\n")
            f.close()
            return
        except:
            pass


def crc16(data):
    crc = 0
    for ch in data:
        crc = crc ^ (ord(ch) * 256)
        for i in range(8):
            if crc & 0x8000:
                crc = ((crc & 0x7FFF) * 2) ^ 0x1021
            else:
                crc = crc * 2
        crc = crc & 0xFFFF
    return crc


def build(msgid, payload=""):
    body = chr(msgid) + payload
    n = len(body) + 2
    c = crc16(body)
    return "\xfd" + chr(n & 255) + chr((n / 256) & 3) + body + chr(c & 255) + chr(c / 256) + "\xdd"


class Parser:
    def __init__(self):
        self.buf = ""

    def feed(self, data):
        self.buf = self.buf + data
        out = []
        while 1:
            i = self.buf.find("\xfd")
            if i < 0:
                self.buf = ""
                break
            self.buf = self.buf[i:]
            if len(self.buf) < 3:
                break
            n = ord(self.buf[1]) + (ord(self.buf[2]) & 3) * 256
            tot = n + 4
            if len(self.buf) < tot:
                break
            fr = self.buf[:tot]
            self.buf = self.buf[tot:]
            if fr[-1] != "\xdd":
                continue
            out.append((ord(fr[3]), fr[4:tot - 3]))
        return out


class Buds:
    def __init__(self):
        self.s = None
        self.p = Parser()
        self.addr = None
        self.chan = 20
        self.secure = 0
        self.not_paired = 0
        self.load_cfg()
        self.info = {"l": -1, "r": -1, "c": -1, "nc": -1, "eq": -1, "ver": 0, "tb": -1}

    def load_cfg(self):
        try:
            f = open(CFG, "r")
            l = f.read().split("\n")
            f.close()
            if len(l) > 0 and len(l[0]) > 10:
                self.addr = l[0]
            if len(l) > 1 and len(l[1]) > 0:
                self.chan = int(l[1])
        except:
            pass

    def save_cfg(self):
        try:
            f = open(CFG, "w")
            f.write("%s\n%d\n" % (str(self.addr), self.chan))
            f.close()
        except:
            pass

    def paired(self):
        # 1 = paired (or unknown), 0 = the phone does not have the buds paired
        if btscan is None or not self.addr or not hasattr(btscan, "is_paired"):
            return 1
        try:
            r = btscan.is_paired(self.addr)
        except:
            return 1
        log("is_paired %s" % str(r))
        # Belle registry can report 0 for buds that are paired; try the connect anyway
        return 1

    def connected(self):
        return self.s is not None

    def close(self):
        self.alive = 0
        if self.s:
            try:
                self.s.close()
            except:
                pass
        self.s = None

    def try_channel(self, ch):
        if not self.paired():
            self.not_paired = 1
            return 0
        try:
            s = socket(AF_BT, SOCK_STREAM, BTPROTO_RFCOMM)
        except:
            import sys
            raise RuntimeError("socket(): " + str(sys.exc_info()[1]))
        if self.secure and set_security is not None:
            try:
                set_security(s, AUTH | ENCRYPT)
                log("set_security ok")
            except:
                import sys
                log("set_security err %s" % str(sys.exc_info()[1]))
        try:
            s.connect((self.addr, ch))
        except:
            import sys
            log("ch %d connect fail: %s" % (ch, str(sys.exc_info()[1])))
            try:
                s.close()
            except:
                pass
            return 0
        log("ch %d CONNECTED" % ch)
        self.s = s
        self.p = Parser()
        e32.ao_sleep(0.3)
        self.send(MSG_GET_ALL)
        for i in range(4):
            log("waiting reply ch %d" % ch)
            self.poll()
            if not self.s:
                return 0
            if self.info["l"] >= 0:
                return 1
        log("ch %d: connected but no status reply" % ch)
        self.close()
        return 0

    def connect(self, note):
        self.not_paired = 0
        if self.addr is None:
            try:
                r = bt_discover()
                self.addr = r[0]
            except:
                a = appuifw.query(u"Buds Bluetooth address (aa:bb:cc:dd:ee:ff)", "text", u"D0:39:FA:08:74:8A")
                if not a:
                    return 0
                self.addr = str(a)
        order = []
        if self.chan:
            order.append(self.chan)
        for ch in order:
            note(u"Trying channel %d" % ch)
            if self.try_channel(ch):
                self.chan = ch
                log("connected ch %d addr %s" % (ch, self.addr))
                self.save_cfg()
                return 1
        return 0

    def send(self, msgid, payload="", retry=1):
        try:
            self.s.send(build(msgid, payload))
            log("tx %d" % msgid)
        except:
            import sys
            log("send err %s" % str(sys.exc_info()[1]))
            self.close()
            if retry and msgid != MSG_GET_ALL:
                if self.try_channel(self.chan):
                    log("reconnected")
                    self.send(msgid, payload, 0)

    def poll(self):
        if not self.s:
            return
        try:
            d = self.s.recv(1024)
        except:
            import sys
            log("recv err %s" % str(sys.exc_info()[1]))
            self.close()
            return
        if d == "":
            log("link closed")
            self.close()
            return
        self.handle(d)

    def parse_ext(self, pl):
        # Buds2 Pro extended status layout (GalaxyBudsClient ExtendedStatusUpdateDecoder)
        i = self.info
        n = len(pl)
        i["sync"] = ord(pl[8]) == 1
        i["eq"] = ord(pl[9])
        i["tb"] = ord(pl[10])
        i["optl"] = (ord(pl[11]) >> 4) & 15
        i["optr"] = ord(pl[11]) & 15
        i["nc"] = ord(pl[12])
        if n > 19:
            i["seam"] = ord(pl[19]) == 0
        if n > 21:
            b = ord(pl[21])
            i["cycr"] = b & 7
            i["cycl"] = (b >> 4) & 7
        if n > 24:
            i["amb"] = ord(pl[23])
            i["nrl"] = ord(pl[24])
        if n > 28:
            i["voice"] = ord(pl[26]) == 1
            i["vdur"] = ord(pl[27])
            i["anc1"] = ord(pl[28]) == 1
        if n > 33:
            i["dtap"] = ord(pl[32]) == 1
            i["side"] = ord(pl[33]) == 1
        if n > 34:
            i["callp"] = ord(pl[34]) == 0
        i["ver"] = i["ver"] + 1
        log("ext tb=%d nc=%d eq=%d amb=%s nrl=%s" % (i["tb"], i["nc"], i["eq"], str(i.get("amb")), str(i.get("nrl"))))

    def handle(self, d):
        h = ""
        for c in d[:70]:
            h = h + ("%02x " % ord(c))
        log("raw %d: %s" % (len(d), h))
        for (mid, pl) in self.p.feed(d):
            log("rx %d %d" % (mid, len(pl)))
            if (mid == MSG_STATUS or mid == MSG_EXT) and len(pl) >= 8:
                self.info["l"] = ord(pl[2])
                self.info["r"] = ord(pl[3])
                self.info["c"] = ord(pl[7])
                if mid == MSG_EXT and len(pl) > 12:
                    self.parse_ext(pl)
            elif mid == 119 and len(pl) >= 1:
                self.info["nc"] = ord(pl[0])



BG = (0, 0, 0)
FG = (240, 245, 243)
SUB = (134, 149, 143)
ACC = (47, 214, 163)
ONACC = (0, 19, 13)
CARD = (27, 30, 33)
LINE = (29, 40, 36)
OFF = (52, 57, 60)
HEAD = BG
CHIPS = [1, 0, 2]
CHIP_NAMES = [u"ANC", u"Off", u"Ambient"]
NC_NEXT = {1: 2, 2: 0, 0: 1}
PAGE_TITLES = [u"Galaxy Buds2 Pro", u"Sound", u"Touch controls", u"Settings", u"Find my earbuds"]
NP = 5
LIST_PAGES = (2, 3)
GREEN = (60, 200, 110)
AMBER = (240, 180, 40)
RED = (230, 70, 70)
GREY = SUB
WHITE = FG
HOME_ITEMS = [("c", "nrl", u"Noise reduction", None), ("c", "amb", u"Ambient sound level", None), ("t", "voice", u"Voice detect", None)]
TOUCH_ITEMS = [("h", None, u"GESTURES", None),
               ("t", "touch", u"Touch controls", u"Master switch"),
               ("t", "tap", u"Single tap", u"Play / pause"),
               ("t", "dbl", u"Double tap", u"Next track"),
               ("t", "tpl", u"Triple tap", u"Previous track"),
               ("t", "hold", u"Touch and hold", u"Uses the action below"),
               ("h", None, u"TOUCH AND HOLD ACTION", None),
               ("c", "optl", u"Left earbud", None),
               ("c", "optr", u"Right earbud", None),
               ("h", None, u"DURING CALLS", None),
               ("t", "dcall", u"Double tap", u"Answer / end call"),
               ("t", "hcall", u"Touch and hold", u"Reject call"),
               ("h", None, u"EARBUD EDGE", None),
               ("t", "dtap", u"Double tap edge", u"Volume up / down")]
SET_ITEMS = [("h", None, u"NOISE CONTROL", None),
             ("c", "cycl", u"Hold cycles, left", None),
             ("c", "cycr", u"Hold cycles, right", None),
             ("t", "anc1", u"Works with one earbud", None),
             ("c", "vdur", u"Voice detect ends after", None),
             ("h", None, u"CONNECTION", None),
             ("t", "seamless", u"Seamless connection", None),
             ("t", "callp", u"Switch audio in calls", None),
             ("h", None, u"SOUND", None),
             ("t", "sync", u"Adjust sound sync", None)]
EQ_ITEMS = [("t", "amp", u"Amplify ambient sound", None), ("t", "side", u"Hear own voice in calls", None)]
CHOICES = {"nrl": (u"Noise reduction", [u"Low", u"High"]),
           "amb": (u"Ambient sound level", [u"Level 1", u"Level 2", u"Level 3", u"Level 4"]),
           "vdur": (u"Voice detect ends after", [u"5 seconds", u"10 seconds", u"15 seconds"]),
           "optl": (u"Hold action: left", [u"Voice assistant", u"Noise control", u"Volume", u"Spotify"]),
           "optr": (u"Hold action: right", [u"Voice assistant", u"Noise control", u"Volume", u"Spotify"]),
           "cycl": (u"Hold cycles: left", [u"ANC, Off", u"ANC, Ambient", u"Ambient, Off"]),
           "cycr": (u"Hold cycles: right", [u"ANC, Off", u"ANC, Ambient", u"Ambient, Off"])}
# value list index -> wire value
OPT_WIRE = [1, 2, 3, 4]
CYC_WIRE = [[1, 0, 1], [1, 1, 0], [0, 1, 1]]
PAGE_ITEMS = {0: HOME_ITEMS, 2: TOUCH_ITEMS, 3: SET_ITEMS}


def acts(page):
    # the rows a key press can land on (section headers skipped)
    out = []
    for it in PAGE_ITEMS[page]:
        if it[0] != "h":
            out.append(it)
    return out
# pointer events (PyS60 1.9.3+ / 2.0 only; None on 1.4.5)
K_DOWN = getattr(key_codes, "EButton1Down", None)
K_UP = getattr(key_codes, "EButton1Up", None)
K_DRAG = getattr(key_codes, "EDrag", None)


class App:
    def __init__(self):
        self.b = Buds()
        self.lock = e32.Ao_lock()
        self.page = 0
        self.hl = [0, 0, 0]
        self.keymode = 0
        self.hits = []
        self.p0 = None
        self.p1 = None
        self.W = 240
        self.H = 320
        self.msg = u""
        self.eq = 3
        self.ringing = 0
        self.pick = None
        self.pick_cb = None
        self.found_once = 0
        self.dead = 0
        self.busy = 0
        self.guide = 0
        self.lastsize = None
        self.timer = e32.Ao_timer()
        self.ctimer = e32.Ao_timer()
        self.flags = {"touch": 1, "tap": 1, "dbl": 1, "tpl": 1, "hold": 1, "dcall": 1, "hcall": 1,
                      "voice": 0, "seamless": 1, "dtap": 1, "amp": 0, "anc1": 0, "callp": 1,
                      "side": 0, "sync": 0}
        self.vals = {"nrl": 0, "amb": 0, "vdur": 1, "optl": 1, "optr": 1, "cycl": 0, "cycr": 0}
        self.known = {}
        self.scroll = [0, 0, 0, 0, 0]
        self.sver = -1
        self.dragged = 0
        self.lasty = 0
        appuifw.app.title = u"Galaxy Buds Manager"
        appuifw.app.screen = "large"
        self.canvas = None
        try:
            self.canvas = appuifw.Canvas(redraw_callback=self.redraw, event_callback=self.on_event, resize_callback=self.on_resize)
        except:
            try:
                self.canvas = appuifw.Canvas(redraw_callback=self.redraw, event_callback=self.on_event)
            except:
                self.canvas = appuifw.Canvas(redraw_callback=self.redraw)
        appuifw.app.body = self.canvas
        self.img = graphics.Image.new(self.csize())
        appuifw.app.exit_key_handler = self.quit
        appuifw.app.menu = [
            (u"Connect", self.connect),
            (u"Refresh battery", self.refresh),
            (u"Set up new buds", self.setup_menu),
            (u"Pair with buds", self.pair_now),
            (u"Forget buds", self.forget),
            (u"Buds address", self.set_addr),
            (u"RFCOMM channel", self.set_chan),
            (u"About", self.about)]
        if TOUCH:
            noise = []
            for k in range(3):
                noise.append((CHIP_NAMES[k], lambda s=self, k=k: s.set_noise(k)))
            appuifw.app.menu = [(u"Noise control", tuple(noise))] + appuifw.app.menu
        c = self.canvas
        c.bind(key_codes.EKeyUpArrow, lambda: self.key_move(-1))
        c.bind(key_codes.EKeyDownArrow, lambda: self.key_move(1))
        c.bind(key_codes.EKeyLeftArrow, lambda: self.key_side(-1))
        c.bind(key_codes.EKeyRightArrow, lambda: self.key_side(1))
        c.bind(key_codes.EKeySelect, self.key_sel)

    def csize(self):
        # Belle reports a canvas shorter than the pane; use the pane minus the softkey bar
        w, h = self.canvas.size
        try:
            lw, lh = appuifw.app.layout(appuifw.EMainPane)[0]
            pass
        except:
            pass
        return (w, h)

    # ---- drawing helpers (all sizes derive from the canvas size) ----
    def fs(self, n):
        return max(9, int(n * self.W / 240.0))

    def tw(self, t, size, bold=0):
        fl = 0
        if bold:
            fl = graphics.FONT_BOLD
        try:
            m = self.img.measure_text(t, font=(None, size, fl))
            return m[1]
        except:
            return len(t) * size * 6 / 10

    def text(self, x, y, t, col, size, bold=0):
        fl = 0
        if bold:
            fl = graphics.FONT_BOLD
        try:
            self.img.text((x, y), t, fill=col, font=(None, size, fl))
        except:
            self.img.text((x, y), t, fill=col)

    def ctext(self, x1, x2, y, t, col, size, bold=0):
        self.text((x1 + x2) / 2 - self.tw(t, size, bold) / 2, y, t, col, size, bold)

    def hit(self, x1, y1, x2, y2, fn):
        self.hits.append((x1, y1, x2, y2, fn))

    def ring(self, cx, cy, r, w, pct, col):
        im = self.img
        n = 48
        pts = []
        for k in range(n + 1):
            a = -math.pi / 2 + 2 * math.pi * k / n
            pts.append((int(cx + r * math.cos(a)), int(cy + r * math.sin(a))))
        for k in range(n):
            im.line((pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1]), outline=LINE, width=w)
        m = int(n * pct / 100)
        for k in range(m):
            im.line((pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1]), outline=col, width=w)

    def bud(self, cx, cy, r, flip):
        im = self.img
        s = 1
        if flip:
            s = -1
        rx = int(r * 0.34)
        ry = int(r * 0.40)
        y0 = cy - int(r * 0.42)
        im.ellipse((cx - rx, y0, cx + rx, y0 + ry * 2), fill=(233, 233, 238))
        ix = cx + s * int(rx * 0.35)
        im.ellipse((ix - rx / 2, y0 + ry / 2, ix + rx / 2, y0 + ry / 2 + ry), fill=(154, 160, 173))
        sw = max(2, rx / 3)
        im.rectangle((cx - sw, y0 + ry * 2 - 3, cx + sw, y0 + ry * 2 + int(r * 0.3)), fill=(233, 233, 238))

    def redraw(self, rect=None):
        try:
            self.sync()
        except:
            import sys
            log("sync err %s" % str(sys.exc_info()[1]))
        if self.img.size != self.csize():
            self.img = graphics.Image.new(self.csize())
        self.paint()
        self.canvas.blit(self.img)

    def on_resize(self, size=None):
        self.redraw()

    def paint(self):
        self.W, self.H = self.csize()
        if (self.W, self.H) != self.lastsize:
            self.lastsize = (self.W, self.H)
            log("canvas %s layout %s" % (str(self.lastsize), str(appuifw.app.layout(appuifw.EMainPane))))
        self.hits = []
        if self.pick:
            self.paint_pick()
            return
        W = self.W
        H = self.H
        im = self.img
        im.rectangle((0, 0, W, H), fill=BG)
        hh = max(26, int(H * 0.075))
        dh = max(14, int(H * 0.05))
        self.hh = hh
        self.dh = dh
        if self.guide:
            self.paint_guide(hh, H)
            im.rectangle((0, 0, W, hh), fill=BG)
            self.paint_header(hh)
            return
        if self.page == 0:
            self.paint_home(hh, H - dh)
        elif self.page == 1:
            self.paint_sound(hh, H - dh)
        elif self.page == 2 or self.page == 3:
            self.paint_list(self.page, hh, H - dh)
        else:
            self.paint_find(hh, H - dh)
        if self.msg and self.page != 0:
            self.ctext(0, W, H - dh - 4, self.msg, AMBER, self.fs(11))
        im.rectangle((0, 0, W, hh), fill=BG)
        im.rectangle((0, H - dh, W, H), fill=BG)
        self.paint_header(hh)
        self.paint_dots(H - dh, dh)

    def title(self):
        if self.guide:
            return u"Set up your buds"
        return PAGE_TITLES[self.page]

    def paint_header(self, hh):
        im = self.img
        W = self.W
        pad = int(W * 0.04)
        self.text(pad, hh / 2 + self.fs(15) / 3, self.title(), FG, self.fs(15), 1)
        col = RED
        if self.b.connected():
            col = GREEN
        r = max(3, hh / 8)
        cx = W - hh - r * 2
        im.ellipse((cx - r, hh / 2 - r, cx + r, hh / 2 + r), fill=col)
        ox = W - hh / 2
        d = max(2, hh / 14)
        for k in range(3):
            y = hh / 2 + (k - 1) * d * 3
            im.ellipse((ox - d, y - d, ox + d, y + d), fill=FG)
        im.line((0, hh, W, hh), outline=LINE)
        self.hit(W - hh * 2, 0, W, hh, self.overflow)

    def paint_dots(self, y0, dh):
        im = self.img
        W = self.W
        r = max(3, dh / 6)
        for k in range(NP):
            cx = W / 2 + (k - 2) * r * 5
            col = OFF
            if k == self.page:
                col = ACC
            im.ellipse((cx - r, y0 + dh / 2 - r, cx + r, y0 + dh / 2 + r), fill=col)
            self.hit(cx - r * 2, y0 - dh, cx + r * 2, self.H, lambda s=self, k=k: s.goto(k))

    def rr(self, x1, y1, x2, y2, r, fill, hl=0):
        im = self.img
        x1 = int(x1)
        y1 = int(y1)
        x2 = int(x2)
        y2 = int(y2)
        r = int(r)
        if r * 2 > y2 - y1:
            r = (y2 - y1) / 2
        if hl:
            self.rr(x1 - 2, y1 - 2, x2 + 2, y2 + 2, r + 2, FG)
        im.rectangle((x1 + r, y1, x2 - r, y2), fill=fill)
        im.rectangle((x1, y1 + r, x2, y2 - r), fill=fill)
        im.ellipse((x1, y1, x1 + 2 * r, y1 + 2 * r), fill=fill)
        im.ellipse((x2 - 2 * r, y1, x2, y1 + 2 * r), fill=fill)
        im.ellipse((x1, y2 - 2 * r, x1 + 2 * r, y2), fill=fill)
        im.ellipse((x2 - 2 * r, y2 - 2 * r, x2, y2), fill=fill)

    def glyph(self, k, cx, cy, R, col, bg):
        # head and shoulders; ANC adds a ring, Ambient adds dots
        im = self.img
        im.ellipse((cx - R * 0.26, cy - R * 0.42, cx + R * 0.26, cy + R * 0.10), fill=col)
        im.ellipse((cx - R * 0.46, cy + R * 0.18, cx + R * 0.46, cy + R * 0.80), fill=col)
        if k == 0:
            rr_ = R * 0.9
            im.ellipse((cx - rr_, cy - rr_, cx + rr_, cy + rr_), outline=col, width=2)
        elif k == 2:
            for a in (-150, -120, -90, -60, -30):
                x = cx + R * 0.82 * math.cos(a * math.pi / 180)
                y = cy + R * 0.82 * math.sin(a * math.pi / 180)
                im.ellipse((x - 2, y - 2, x + 2, y + 2), fill=col)

    def switch(self, rx, cy, rh, on):
        w = int(rh * 1.05)
        h = int(rh * 0.56)
        x = rx - w
        y = cy - h / 2
        bg = OFF
        if on:
            bg = ACC
        self.rr(x, y, x + w, y + h, h / 2, bg)
        k = h - 6
        kx = x + 3
        kc = SUB
        if on:
            kx = x + w - 3 - k
            kc = FG
        self.img.ellipse((kx, y + 3, kx + k, y + 3 + k), fill=kc)

    def row(self, y, h, label, kind, hlflag, sub=None):
        W = self.W
        pad = int(W * 0.04)
        self.rr(pad, y, W - pad, y + h, h / 2 - 2, CARD, hlflag)
        ty = y + h / 2 + self.fs(13) / 3
        if sub:
            ty = y + h / 2 - 1
            self.text(pad * 2 + 4, y + h - self.fs(8), sub, SUB, self.fs(9))
        self.text(pad * 2 + 4, ty, label, FG, self.fs(13))
        self.switch(W - pad * 2, y + h / 2, h * 0.9, self.flags[kind])
        self.hit(pad, y, W - pad, y + h, lambda s=self, k=kind: s.do_flag(k))

    def crow(self, y, h, label, key, hlflag):
        W = self.W
        pad = int(W * 0.04)
        self.rr(pad, y, W - pad, y + h, h / 2 - 2, CARD, hlflag)
        self.text(pad * 2 + 4, y + h / 2 + self.fs(13) / 3, label, FG, self.fs(13))
        v = u"--"
        if self.b.connected() or self.known.get(key):
            v = CHOICES[key][1][self.vals[key]]
        vx = W - pad * 2 - self.fs(10)
        self.text(vx - self.tw(v, self.fs(12)), y + h / 2 + self.fs(12) / 3, v, ACC, self.fs(12))
        self.text(vx + 2, y + h / 2 + self.fs(12) / 3, u">", SUB, self.fs(12))
        self.hit(pad, y, W - pad, y + h, lambda s=self, k=key: s.do_choice(k))

    def item_row(self, y, h, it, hlflag):
        if it[0] == "t":
            self.row(y, h, it[2], it[1], hlflag, it[3])
        else:
            self.crow(y, h, it[2], it[1], hlflag)

    def paint_list(self, page, y0, y1):
        items = PAGE_ITEMS[page]
        W = self.W
        bh = y1 - y0
        pad = int(W * 0.04)
        rh = max(40, int(bh * 0.12))
        gap = int(bh * 0.018)
        hhh = self.fs(11) + gap * 2
        tops = []
        y = gap
        for it in items:
            tops.append(y)
            if it[0] == "h":
                y = y + hhh
            else:
                y = y + rh + gap
        total = y + gap
        view = bh
        mx = total - view
        if mx < 0:
            mx = 0
        sc = self.scroll[page]
        if self.keymode:
            h = self.hl[page]
            n = -1
            for i in range(len(items)):
                if items[i][0] != "h":
                    n = n + 1
                    if n == h:
                        if tops[i] < sc + hhh:
                            sc = tops[i] - hhh
                        if tops[i] + rh > sc + view:
                            sc = tops[i] + rh - view + gap
        if sc > mx:
            sc = mx
        if sc < 0:
            sc = 0
        self.scroll[page] = sc
        n = -1
        for i in range(len(items)):
            it = items[i]
            y = y0 + tops[i] - sc
            if it[0] == "h":
                if y + hhh >= y0 and y <= y1:
                    self.text(pad * 2, y + hhh - gap - 1, it[2], ACC, self.fs(10), 1)
                continue
            n = n + 1
            if y + rh < y0 or y > y1:
                continue
            self.item_row(y, rh, it, self.keymode and self.hl[page] == n)
        if mx > 0:
            bx = W - 4
            bt = y0 + int(bh * sc / total)
            bb = y0 + int(bh * (sc + view) / total)
            self.img.rectangle((bx - 1, bt, bx + 1, bb), fill=OFF)

    def paint_home(self, y0, y1):
        im = self.img
        W = self.W
        bh = y1 - y0
        pad = int(W * 0.04)
        con = self.b.connected()
        cy = y0 + int(bh * 0.125)
        r = int(min(W * 0.13, bh * 0.085))
        rw = max(4, int(r * 0.16))
        names = [u"L", u"R"]
        for i in range(2):
            cx = int(W * (0.25 + 0.5 * i))
            v = self.b.info["l"]
            if i == 1:
                v = self.b.info["r"]
            ok = con and v >= 0
            col = ACC
            p = 0
            t = u"%s --" % names[i]
            if ok:
                p = v
                t = u"%s %d%%" % (names[i], v)
                if v < 40:
                    col = AMBER
                if v < 15:
                    col = RED
            self.ring(cx, cy, r, rw, p, col)
            self.bud(cx, cy, r, i)
            self.ctext(cx - r * 2, cx + r * 2, cy + r + self.fs(14), t, FG, self.fs(13), 1)
        c = self.b.info["c"]
        if c == 0:
            c = -1
        t = u"Case --"
        if con and c >= 0:
            t = u"Case %d%%" % c
        if con:
            t = t + u"  -  Connected"
        else:
            t = t + u"  -  Offline"
        self.ctext(0, W, cy + r + self.fs(14) + self.fs(15), t, SUB, self.fs(10))
        # noise card
        cy0 = y0 + int(bh * 0.35)
        ch = int(bh * 0.24)
        self.rr(pad, cy0, W - pad, cy0 + ch, 26, CARD, self.keymode and self.hl[0] == 0)
        if not con:
            self.ctext(pad, W - pad, cy0 + ch * 0.36, u"Buds not connected", FG, self.fs(14), 1)
            bx1 = pad * 3
            bx2 = W - pad * 3
            by1 = cy0 + int(ch * 0.5)
            by2 = cy0 + ch - int(ch * 0.14)
            self.rr(bx1, by1, bx2, by2, (by2 - by1) / 2, ACC)
            self.ctext(bx1, bx2, (by1 + by2) / 2 + self.fs(14) / 3, u"Connect", ONACC, self.fs(14), 1)
            self.hit(pad, cy0, W - pad, cy0 + ch, self.do_noise)
        else:
            nr = int(min(ch * 0.27, W * 0.075))
            ny = cy0 + int(ch * 0.40)
            xs = [pad + int((W - pad * 2) * 0.17), W / 2, W - pad - int((W - pad * 2) * 0.17)]
            im.line((xs[0], ny, xs[2], ny), outline=OFF, width=4)
            nc = self.b.info["nc"]
            for k in range(3):
                sel = (CHIPS[k] == nc)
                fill = OFF
                gc = SUB
                lc = SUB
                if sel:
                    fill = ACC
                    gc = ONACC
                    lc = ACC
                im.ellipse((xs[k] - nr, ny - nr, xs[k] + nr, ny + nr), fill=fill)
                self.glyph(k, xs[k], ny, nr, gc, fill)
                self.ctext(xs[k] - nr * 2, xs[k] + nr * 2, ny + nr + self.fs(14), CHIP_NAMES[k], lc, self.fs(11), sel)
                self.hit(xs[k] - nr - 14, cy0, xs[k] + nr + 14, cy0 + ch, lambda s=self, k=k: s.set_noise(k))
        # toggles
        ry = cy0 + ch + int(bh * 0.025)
        rh = int(bh * 0.095)
        for j in range(len(HOME_ITEMS)):
            self.item_row(ry + j * (rh + int(bh * 0.02)), rh, HOME_ITEMS[j], self.keymode and self.hl[0] == 1 + j)
        if self.msg:
            self.ctext(0, W, y1 - 4, self.msg, AMBER, self.fs(11))

    def nc_next_name(self):
        n = NC_NEXT.get(self.b.info["nc"], 1)
        for k in range(3):
            if CHIPS[k] == n:
                return CHIP_NAMES[k]
        return u"ANC"

    def paint_sound(self, y0, y1):
        im = self.img
        W = self.W
        bh = y1 - y0
        pad = int(W * 0.04)
        tw_ = (W - pad * 3) / 2
        th = int(bh * 0.15)
        gap = int(bh * 0.025)
        for i in range(6):
            x = pad + (i % 2) * (tw_ + pad)
            y = y0 + gap + (i / 2) * (th + gap)
            sel = (i == self.eq)
            bg = CARD
            tc = FG
            sc = SUB
            if sel:
                bg = ACC
                tc = ONACC
                sc = ONACC
            self.rr(x, y, x + tw_, y + th, 18, bg, self.keymode and self.hl[1] == i)
            self.text(x + pad + 2, y + th * 0.45, EQ_NAMES[i], tc, self.fs(13), 1)
            self.text(x + pad + 2, y + th * 0.82, EQ_SUBS[i], sc, self.fs(10))
            self.hit(x, y, x + tw_, y + th, lambda s=self, i=i: s.do_eq(i))
        ty = y0 + gap + 3 * (th + gap) + gap
        rh = int(bh * 0.1)
        for j in range(len(EQ_ITEMS)):
            self.item_row(ty + j * (rh + gap), rh, EQ_ITEMS[j], self.keymode and self.hl[1] == 6 + j)

    def paint_find(self, y0, y1):
        im = self.img
        W = self.W
        bh = y1 - y0
        R = int(min(W * 0.22, bh * 0.15))
        cx = W / 2
        cy = y0 + int(bh * 0.21)
        col = ACC
        if self.ringing:
            col = RED
        im.ellipse((cx - R - R / 5, cy - R - R / 5, cx + R + R / 5, cy + R + R / 5), outline=LINE, width=3)
        im.ellipse((cx - R, cy - R, cx + R, cy + R), fill=col)
        t = u"START"
        if self.ringing:
            t = u"STOP"
        self.ctext(cx - R, cx + R, cy + self.fs(18) / 3, t, ONACC, self.fs(18), 1)
        if self.keymode and self.hl[2] == 0:
            im.ellipse((cx - R - R / 3, cy - R - R / 3, cx + R + R / 3, cy + R + R / 3), outline=FG, width=2)
        self.hit(cx - R, cy - R, cx + R, cy + R, self.do_find)
        st = u"Tap to ring both buds"
        if self.ringing:
            st = u"Ringing both buds"
        ty = cy + R + R / 5 + self.fs(16)
        self.ctext(0, W, ty, st, FG, self.fs(13), 1)
        self.ctext(0, W, ty + self.fs(14), u"Take the buds out of your ears first. It is loud.", SUB, self.fs(9))

    def paint_guide(self, y0, y1):
        im = self.img
        W = self.W
        bh = y1 - y0
        pad = int(W * 0.04)
        self.ctext(0, W, y0 + int(bh * 0.07), u"Pair your buds first", FG, self.fs(16), 1)
        steps = [(u"Open the case, hold the touchpad", u"until the light blinks"),
                 (u"Pair the buds in the phone", u"Bluetooth settings"),
                 (u"Connect them as audio,", u"then come back here")]
        sh = int(bh * 0.15)
        sy = y0 + int(bh * 0.13)
        for i in range(3):
            y = sy + i * (sh + int(bh * 0.025))
            self.rr(pad, y, W - pad, y + sh, 20, CARD)
            nr = int(sh * 0.3)
            im.ellipse((pad * 2, y + sh / 2 - nr, pad * 2 + nr * 2, y + sh / 2 + nr), fill=ACC)
            self.ctext(pad * 2, pad * 2 + nr * 2, y + sh / 2 + self.fs(13) / 3, u"%d" % (i + 1), ONACC, self.fs(13), 1)
            self.text(pad * 3 + nr * 2, y + sh / 2 - 2, steps[i][0], FG, self.fs(11))
            self.text(pad * 3 + nr * 2, y + sh / 2 + self.fs(11), steps[i][1], SUB, self.fs(10))
        by1 = sy + 3 * (sh + int(bh * 0.025)) + int(bh * 0.01)
        by2 = by1 + int(bh * 0.1)
        self.rr(pad, by1, W - pad, by2, (by2 - by1) / 2, ACC)
        self.ctext(pad, W - pad, (by1 + by2) / 2 + self.fs(14) / 3, u"Open Bluetooth settings", ONACC, self.fs(14), 1)
        self.hit(pad, by1, W - pad, by2, self.defer_bt)
        self.ctext(0, W, by2 + self.fs(20), u"This app finds the buds by itself", SUB, self.fs(10))
        self.ctext(0, W, by2 + self.fs(20) + self.fs(13), u"and connects when you return.", SUB, self.fs(10))
        if self.msg:
            self.ctext(0, W, y1 - 4, self.msg, AMBER, self.fs(11))

    def paint_pick(self):
        im = self.img
        W, H = self.csize()
        title, items, idx, cur = self.pick
        im.rectangle((0, 0, W, H), fill=(8, 8, 12))
        im.rectangle((0, 0, W, 30), fill=HEAD)
        self.text(8, 21, title, WHITE, 18, 1)
        y = 36
        first = 0
        if idx > 5:
            first = idx - 5
        for i in range(first, len(items)):
            if y > H - 36:
                break
            bg = CARD
            if i == idx:
                bg = (20, 60, 50)
            im.rectangle((6, y, W - 6, y + 28), fill=bg)
            if i == idx:
                im.rectangle((6, y, 9, y + 28), fill=ACC)
            self.text(18, y + 20, items[i], WHITE, 14, i == idx)
            if i == cur:
                im.ellipse((W - 30, y + 8, W - 18, y + 20), fill=ACC)
                im.ellipse((W - 27, y + 11, W - 21, y + 17), fill=WHITE)
            y = y + 31
        self.ctext(0, W, H - 4, u"Select: apply     Left: cancel", GREY, 11)

    # ---- input ----
    def defer(self, fn):
        # run outside the canvas event callback (popups, BT sends)
        self.ctimer.cancel()
        self.ctimer.after(0.05, fn)

    def on_event(self, ev):
        if K_DOWN is None:
            return
        try:
            t = ev["type"]
        except:
            return
        if t != K_DOWN and t != K_UP and t != K_DRAG:
            return
        if DEBUG_EV and t != K_DRAG:
            log("ev %s %s busy=%s p0=%s" % (str(t), str(ev.get("pos")), str(self.busy), str(self.p0)))
        try:
            p = ev["pos"]
        except:
            p = self.p1
        if p is None:
            return
        if t == K_DOWN:
            self.p0 = p
            self.p1 = p
            self.dragged = 0
            self.lasty = p[1]
        elif t == K_DRAG:
            self.p1 = p
            if self.page in LIST_PAGES and not self.guide and self.p0 is not None and not self.busy:
                tdx = abs(p[0] - self.p0[0])
                tdy = abs(p[1] - self.p0[1])
                if self.dragged or (tdy > self.W / 25 and tdy > tdx):
                    self.dragged = 1
                    self.scroll[self.page] = self.scroll[self.page] - (p[1] - self.lasty)
                    self.keymode = 0
                    self.redraw()
            self.lasty = p[1]
        else:
            if self.p0 is None or self.busy:
                self.p0 = None
                return
            self.keymode = 0
            dx = p[0] - self.p0[0]
            dy = p[1] - self.p0[1]
            self.p0 = None
            if self.dragged:
                self.dragged = 0
                return
            if abs(dx) > self.W / 5 and abs(dx) > abs(dy):
                if dx < 0:
                    self.goto((self.page + 1) % NP)
                else:
                    self.goto((self.page + NP - 1) % NP)
            elif abs(dx) < self.W / 12 and abs(dy) < self.W / 12:
                self.tap(p[0], p[1])

    def tap(self, x, y):
        if self.pick:
            return
        for k in range(len(self.hits) - 1, -1, -1):
            h = self.hits[k]
            if x >= h[0] and x <= h[2] and y >= h[1] and y <= h[3]:
                self.defer(h[4])
                return

    def goto(self, k):
        self.page = k
        self.redraw()

    def overflow(self):
        names = [u"Connect", u"Refresh battery", u"Set up new buds", u"Pair with buds",
                 u"Forget buds", u"Buds address", u"RFCOMM channel", u"About", u"Exit"]
        fns = [self.connect, self.refresh, self.setup_menu, self.pair_now,
               self.forget, self.set_addr, self.set_chan, self.about, self.quit]
        was = self.busy
        self.busy = 1
        i = appuifw.popup_menu(names, u"Buds")
        self.busy = was
        if i is not None:
            fns[i]()
        self.redraw()

    def key_side(self, d):
        self.keymode = 1
        if self.pick:
            if d < 0:
                self.pick = None
                self.redraw()
            return
        self.page = (self.page + d + NP) % NP
        self.redraw()

    def key_move(self, d):
        self.keymode = 1
        if self.pick:
            t, it, i, c = self.pick
            self.pick = (t, it, (i + d + len(it)) % len(it), c)
            self.redraw()
            return
        n = [4, 8, len(acts(2)), len(acts(3)), 1][self.page]
        self.hl[self.page] = (self.hl[self.page] + d + n) % n
        self.redraw()

    def key_sel(self):
        self.keymode = 1
        if self.pick:
            t, it, i, c = self.pick
            cb = self.pick_cb
            self.pick = None
            if cb:
                cb(i)
            self.redraw()
            return
        h = self.hl[self.page]
        if self.page == 0:
            if h == 0:
                self.do_noise()
            else:
                self.activate(HOME_ITEMS[h - 1])
        elif self.page == 1:
            if h < 6:
                self.do_eq(h)
            else:
                self.activate(EQ_ITEMS[h - 6])
        elif self.page == 4:
            self.do_find()
        else:
            self.activate(acts(self.page)[h])

    # ---- actions ----
    def note(self, t):
        self.msg = t
        self.redraw()

    def need(self):
        if not self.b.connected():
            self.msg = u"Not connected"
            self.redraw()
            return 0
        return 1

    def after_send(self):
        if not self.b.connected():
            self.msg = u"Connection lost"
        self.redraw()

    def do_noise(self):
        if not self.b.connected():
            self.connect()
            return
        n = NC_NEXT.get(self.b.info["nc"], 1)
        for k in range(3):
            if CHIPS[k] == n:
                self.set_noise(k)

    def do_eq(self, i):
        if not self.need():
            return
        self.eq = i
        self.b.send(MSG_EQ, chr(i + 1))
        self.after_send()

    def do_find(self):
        if not self.need():
            return
        self.ringing = not self.ringing
        if self.ringing:
            self.b.send(MSG_FIND_ON)
        else:
            self.b.send(MSG_FIND_OFF)
        self.after_send()

    def b01(self, v):
        if v:
            return 1
        return 0

    def activate(self, it):
        if it[0] == "t":
            self.do_flag(it[1])
        else:
            self.do_choice(it[1])

    def send_touch(self):
        f = self.flags
        pl = ""
        for k in ("touch", "tap", "dbl", "tpl", "hold", "dcall", "hcall"):
            pl = pl + chr(self.b01(f[k]))
        self.b.send(MSG_LOCK, pl)

    def do_flag(self, kind):
        if not self.need():
            return
        v = not self.flags[kind]
        self.flags[kind] = v
        n = self.b01(v)
        try:
            if kind in ("touch", "tap", "dbl", "tpl", "hold", "dcall", "hcall"):
                self.send_touch()
            elif kind == "voice":
                self.b.send(MSG_VOICE, chr(n))
            elif kind == "seamless":
                self.b.send(MSG_SEAMLESS, chr(1 - n))
            elif kind == "dtap":
                self.b.send(MSG_DTAP, chr(n))
            elif kind == "amp":
                self.b.send(MSG_AMPLIFY, chr(n))
            elif kind == "anc1":
                self.b.send(MSG_ANC1, chr(n))
            elif kind == "callp":
                self.b.send(MSG_CALLPATH, chr(1 - n))
            elif kind == "side":
                self.b.send(MSG_SIDETONE, chr(n))
            elif kind == "sync":
                self.b.send(MSG_SYNC, chr(n))
        except:
            import sys
            log("flag error %s" % str(sys.exc_info()[1]))
        self.after_send()

    def do_choice(self, key):
        if not self.need():
            return
        title, items = CHOICES[key]
        cur = self.vals[key]
        self.show_pick(title, items, cur, cur, lambda i, s=self, k=key: s.set_choice(k, i))

    def set_choice(self, key, i):
        self.vals[key] = i
        self.known[key] = 1
        try:
            if key == "nrl":
                self.b.send(MSG_NR_LEVEL, chr(i))
            elif key == "amb":
                self.b.send(MSG_AMB_VOL, chr(i))
            elif key == "vdur":
                self.b.send(MSG_VDUR, chr(i))
            elif key == "optl" or key == "optr":
                self.b.send(MSG_TOUCHOPT, chr(OPT_WIRE[self.vals["optl"]]) + chr(OPT_WIRE[self.vals["optr"]]))
            elif key == "cycl" or key == "cycr":
                pl = ""
                for c in CYC_WIRE[self.vals["cycl"]] + CYC_WIRE[self.vals["cycr"]]:
                    pl = pl + chr(c)
                self.b.send(MSG_HOLD_CYCLE, pl)
        except:
            import sys
            log("choice error %s" % str(sys.exc_info()[1]))
        self.after_send()

    def sync(self):
        # copy what the buds reported into the switches and choices
        i = self.b.info
        if i["ver"] == self.sver:
            return
        self.sver = i["ver"]
        f = self.flags
        tb = i["tb"]
        if tb >= 0:
            f["touch"] = (tb & 128) != 0
            f["tap"] = (tb & 8) != 0
            f["dbl"] = (tb & 4) != 0
            f["tpl"] = (tb & 2) != 0
            f["hold"] = (tb & 1) != 0
            f["dcall"] = (tb & 16) != 0
            f["hcall"] = (tb & 32) != 0
        for pair in (("seam", "seamless"), ("voice", "voice"), ("anc1", "anc1"), ("dtap", "dtap"),
                     ("side", "side"), ("callp", "callp"), ("sync", "sync")):
            if i.has_key(pair[0]):
                f[pair[1]] = i[pair[0]]
        v = self.vals
        if i.has_key("nrl"):
            v["nrl"] = min(1, i["nrl"])
            v["amb"] = min(3, i["amb"])
            self.known["nrl"] = 1
            self.known["amb"] = 1
        if i.has_key("vdur"):
            v["vdur"] = min(2, i["vdur"])
            self.known["vdur"] = 1
        for pair in (("optl", "optl"), ("optr", "optr")):
            if i.has_key(pair[0]):
                for k in range(len(OPT_WIRE)):
                    if OPT_WIRE[k] == i[pair[0]]:
                        v[pair[1]] = k
                        self.known[pair[1]] = 1
        for pair in (("cycl", "cycl"), ("cycr", "cycr")):
            if i.has_key(pair[0]):
                b = i[pair[0]]
                k = -1
                if b == 5:
                    k = 0
                elif b == 6:
                    k = 1
                elif b == 3:
                    k = 2
                if k >= 0:
                    v[pair[1]] = k
                    self.known[pair[1]] = 1
        if i["eq"] >= 1 and i["eq"] <= 6:
            self.eq = i["eq"] - 1

    def show_pick(self, title, items, idx, cur, cb):
        if TOUCH:
            was = self.busy
            self.busy = 1
            i = appuifw.popup_menu(items, title)
            self.busy = was
            if i is not None:
                cb(i)
        else:
            self.pick_cb = cb
            self.pick = (title, items, idx, cur)
        self.redraw()

    def set_noise(self, k):
        if not self.b.connected():
            appuifw.note(u"Not connected", "error")
            return
        self.b.send(MSG_NC, chr(CHIPS[k]))
        self.b.info["nc"] = CHIPS[k]
        self.after_send()

    def connect(self):
        try:
            self.busy = 1
            self.b.close()
            if self.b.addr is None:
                self.auto_addr()
            if self.b.addr is None:
                self.guide = 1
                self.busy = 0
                self.redraw()
                return
            self.note(u"Connecting...")
            if not self.b.connect(self.note):
                if self.b.not_paired:
                    self.msg = u"Buds not found. Options > Set up new buds"
                else:
                    self.msg = u"No reply. Buds in ears? Channel?"
            else:
                self.msg = u""
        except:
            import sys
            m = str(sys.exc_info()[1])
            log("connect error " + m)
            self.msg = unicode(m)
        self.busy = 0
        self.redraw()

    def refresh(self):
        if not self.b.connected():
            return self.connect()
        self.note(u"Refreshing...")
        self.b.close()
        if not self.b.try_channel(self.b.chan):
            self.msg = u"Connection lost"
        else:
            self.msg = u""
        self.redraw()

    def scan(self):
        # returns list of (addr, name); empty list if the scanner is missing
        if btscan is None:
            return None
        try:
            r = btscan.scan(12)
        except:
            import sys
            log("scan err %s" % str(sys.exc_info()[1]))
            return None
        out = []
        for d in r:
            out.append((str(d[0]), d[1]))
        return out

    def forget(self):
        if btscan is None or not self.b.addr:
            return
        if not appuifw.query(u"Remove the buds pairing from this phone?", "query"):
            return
        self.b.close()
        try:
            r = btscan.unpair(self.b.addr)
        except:
            r = -1
        log("unpair %s" % str(r))
        self.msg = u"Buds removed from paired devices"
        self.redraw()

    def pair_now(self):
        if btscan is None or not self.b.addr:
            appuifw.note(u"Pairing needs the scan module and a saved address", "error")
            return
        self.b.close()
        self.busy = 1
        self.note(u"Pairing... accept on the phone if asked")
        try:
            pe = btscan.pair(self.b.addr, self.b.chan, 40)
            log("pair result %s" % str(pe))
            self.msg = u"Pair result %s" % unicode(str(pe))
        except:
            import sys
            log("pair exc %s" % str(sys.exc_info()[1]))
            self.msg = u"Pair error"
        self.busy = 0
        self.redraw()

    def find_paired(self):
        # address of a paired Galaxy Buds in the phone's Bluetooth list, or None
        if btscan is None or not hasattr(btscan, "paired"):
            return None
        try:
            pl = btscan.paired()
            log("paired list %s" % str(pl))
            for d in pl:
                n = d[1].lower()
                if n.find(u"bud") >= 0 or n.find(u"galaxy") >= 0:
                    return str(d[0])
            for d in pl:
                # no name in the registry view: audio/video major device class (4)
                if len(d) > 2 and ((d[2] >> 8) & 31) == 4:
                    return str(d[0])
        except:
            import sys
            log("paired() err %s" % str(sys.exc_info()[1]))
        return None

    def auto_addr(self):
        a = self.find_paired()
        if a:
            log("auto address %s" % a)
            self.b.addr = a
            self.b.save_cfg()
            self.guide = 0
        return a

    def defer_bt(self):
        try:
            e32.start_exe(u"Z:\\sys\\bin\\gsapp.exe", u"")
        except:
            import sys
            log("open settings err %s" % str(sys.exc_info()[1]))
            self.msg = u"Open Settings > Connectivity > Bluetooth"
            self.redraw()

    def setup_menu(self):
        # guide first; the old scan-and-pair flow stays as "Pair with buds"
        self.b.close()
        self.guide = 1
        self.msg = u""
        self.redraw()

    def setup(self):
        if self.found_once == 0:
            appuifw.note(u"Put the buds in pairing mode: open the case lid with both buds inside and hold the case button until the light flashes. Pick the buds in the next list. Accept the pairing request, and if asked for a passcode enter 0000.", "info")
        self.found_once = 1
        self.b.close()
        self.note(u"Scanning for devices...")
        self.found = self.scan()
        if self.found is None:
            self.setup_manual()
            return
        items = []
        for d in self.found:
            nm = d[1]
            if not nm:
                nm = u"Unknown"
            items.append(nm + u"  " + unicode(d[0][-8:]))
        items.append(u"Scan again")
        items.append(u"Enter address manually")
        self.show_pick(u"Select your buds", items, 0, -1, self.setup_choose)

    def setup_choose(self, i):
        if i == len(self.found):
            self.setup()
            return
        if i > len(self.found):
            self.setup_manual()
            return
        self.setup_connect(self.found[i][0])

    def setup_manual(self):
        a = appuifw.query(u"Buds address (aa:bb:cc:dd:ee:ff)", "text", u"")
        if a:
            self.setup_connect(str(a))

    def setup_connect(self, a):
        old = (self.b.addr, self.b.chan)
        self.b.addr = a
        self.note(u"Pairing... accept on the phone if asked")
        self.busy = 1
        ok = 0
        self.b.secure = 1
        try:
            pe = -999
            if btscan is not None and hasattr(btscan, "pair"):
                self.note(u"Pairing with the buds... accept on the phone if asked")
                pe = btscan.pair(a, self.b.chan, 40)
                log("pair result %s" % str(pe))
            self.note(u"Connecting...")
            ok = self.b.connect(self.note)
        except:
            import sys
            log("setup connect err %s" % str(sys.exc_info()[1]))
        self.busy = 0
        self.b.secure = 0
        if ok:
            self.msg = u""
            appuifw.note(u"Buds paired and connected. For music and calls open Bluetooth > Paired devices > the buds > Options > Connect to audio device.", "conf")
        else:
            self.b.addr, self.b.chan = old
            self.msg = u"Setup failed. Retry or check the buds"
        self.redraw()

    def set_addr(self):
        d = u"D0:39:FA:08:74:8A"
        if self.b.addr:
            d = unicode(self.b.addr)
        a = appuifw.query(u"Buds Bluetooth address", "text", d)
        if a:
            self.b.addr = str(a)
            self.b.save_cfg()

    def set_chan(self):
        c = appuifw.query(u"RFCOMM channel (Buds2 Pro: 20)", "number", self.b.chan)
        if c:
            self.b.chan = int(c)
            self.b.save_cfg()

    def about(self):
        appuifw.note(u"Galaxy Buds Manager " + VERSION + u"\nGalaxy Buds client", "info")

    def quit(self):
        self.dead = 1
        try:
            self.timer.cancel()
        except:
            pass
        self.b.close()
        self.lock.signal()

    def tick(self):
        if self.dead:
            return
        if self.b.connected() and not self.busy and not self.pick:
            if not self.b.paired():
                self.b.close()
                self.msg = u"Buds not found. Options > Set up new buds"
                self.redraw()
        if self.guide and not self.busy:
            if self.auto_addr():
                self.redraw()
        if not self.b.connected() and self.b.addr and not self.pick and not self.busy and not self.guide:
            self.busy = 1
            try:
                if self.b.connect(self.note):
                    self.msg = u""
                elif self.b.not_paired:
                    self.msg = u"Buds not found. Options > Set up new buds"
                else:
                    self.msg = u"Waiting for buds..."
            except:
                self.msg = u"Waiting for buds..."
            self.busy = 0
            self.redraw()
        self.timer.after(8, self.tick)

    def run(self):
        self.redraw()
        e32.ao_sleep(0.2)
        try:
            appuifw.app.screen = "large"
            appuifw.app.body = self.canvas
        except:
            pass
        e32.ao_sleep(0.3)
        self.redraw()
        if not self.b.addr and not self.auto_addr():
            self.guide = 1
            self.redraw()
        self.timer.after(1, self.tick)
        self.lock.wait()


def main():
    App().run()
    appuifw.app.set_exit()
