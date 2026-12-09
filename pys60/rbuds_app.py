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

VERSION = u"0.9.1"
LOG = "E:\\retrobuds_log.txt"

MSG_STATUS = 96
MSG_EXT = 97
MSG_GET_ALL = 38
MSG_NC = 120
MSG_EQ = 134
MSG_FIND_ON = 160
MSG_FIND_OFF = 161

NC_NAMES = [u"Off", u"Noise cancelling", u"Ambient sound", u"Adaptive"]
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
CFG = "C:\\Data\\retrobuds.cfg"
MSG_VOICE = 122
MSG_SEAMLESS = 175
MSG_DTAP = 149
MSG_AMPLIFY = 126
MSG_LOCK = 144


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
        self.info = {"l": -1, "r": -1, "c": -1, "nc": -1, "eq": -1}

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
        if r < 0:
            return 1
        return r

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
                    self.info["eq"] = ord(pl[11])
                    self.info["nc"] = ord(pl[12])
            elif mid == 119 and len(pl) >= 1:
                self.info["nc"] = ord(pl[0])



BG = (0, 0, 0)
FG = (240, 245, 243)
SUB = (134, 149, 143)
ACC = (47, 214, 163)
ONACC = (0, 19, 13)
CARD = (15, 23, 20)
LINE = (29, 40, 36)
OFF = (38, 51, 46)
HEAD = BG
CHIPS = [1, 0, 2]
CHIP_NAMES = [u"ANC", u"Off", u"Ambient"]
NC_NEXT = {1: 2, 2: 0, 0: 1}
PAGE_TITLES = [u"Galaxy Buds2 Pro", u"Sound", u"Find my earbuds"]
GREEN = (60, 200, 110)
AMBER = (240, 180, 40)
RED = (230, 70, 70)
GREY = SUB
WHITE = FG
PILLS = [("touch", u"Touch controls"), ("seamless", u"Seamless"), ("dtap", u"Double tap")]
TOGGLES = [("voice", u"Voice detect"), ("amp", u"Amplify ambient")]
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
        self.timer = e32.Ao_timer()
        self.ctimer = e32.Ao_timer()
        self.flags = {"touch": 1, "voice": 0, "seamless": 1, "dtap": 1, "amp": 0}
        self.rows = [("noise", u"Noise control", 0), ("eq", u"Equalizer", 0),
                     ("touch", u"Touch controls", 0), ("voice", u"Voice detect", 0),
                     ("seamless", u"Seamless connection", 0), ("dtap", u"Double tap earbud edge", 0),
                     ("amp", u"Amplify ambient sound", 0), ("find", u"Find my earbuds", 0)]
        appuifw.app.title = u"Galaxy Buds Manager"
        appuifw.app.screen = "normal"
        self.canvas = None
        try:
            self.canvas = appuifw.Canvas(redraw_callback=self.redraw, event_callback=self.on_event, resize_callback=self.on_resize)
        except:
            try:
                self.canvas = appuifw.Canvas(redraw_callback=self.redraw, event_callback=self.on_event)
            except:
                self.canvas = appuifw.Canvas(redraw_callback=self.redraw)
        appuifw.app.body = self.canvas
        self.img = graphics.Image.new(self.canvas.size)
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
            ctl = []
            for i in range(1, len(self.rows)):
                ctl.append((self.rows[i][1], lambda s=self, i=i: s.touch_row(i)))
            appuifw.app.menu = [(u"Noise control", tuple(noise)),
                                (u"Controls", tuple(ctl))] + appuifw.app.menu
        c = self.canvas
        c.bind(key_codes.EKeyUpArrow, lambda: self.key_move(-1))
        c.bind(key_codes.EKeyDownArrow, lambda: self.key_move(1))
        c.bind(key_codes.EKeyLeftArrow, lambda: self.key_side(-1))
        c.bind(key_codes.EKeyRightArrow, lambda: self.key_side(1))
        c.bind(key_codes.EKeySelect, self.key_sel)

    # ---- drawing helpers (all sizes derive from the canvas size) ----
    def fs(self, n):
        return max(9, int(n * self.W / 240.0))

    def tw(self, t, size):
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
        self.text((x1 + x2) / 2 - self.tw(t, size) / 2, y, t, col, size, bold)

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
        ry = int(r * 0.42)
        im.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(233, 233, 238))
        ix = cx + s * int(rx * 0.6)
        im.ellipse((ix - rx / 2, cy - ry / 2 - ry / 4, ix + rx / 2, cy + ry / 4), fill=(154, 160, 173))
        sw = max(2, rx / 3)
        im.rectangle((cx - sw, cy + ry - 2, cx + sw, cy + ry + ry / 2), fill=(233, 233, 238))

    def redraw(self, rect=None):
        if self.img.size != self.canvas.size:
            self.img = graphics.Image.new(self.canvas.size)
        self.paint()
        self.canvas.blit(self.img)

    def on_resize(self, size=None):
        self.redraw()

    def paint(self):
        self.W, self.H = self.canvas.size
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
        self.paint_header(hh)
        if self.page == 0:
            self.paint_home(hh, H - dh)
        elif self.page == 1:
            self.paint_sound(hh, H - dh)
        else:
            self.paint_find(hh, H - dh)
        self.paint_dots(H - dh, dh)
        if self.msg and self.page != 0:
            self.ctext(0, W, H - dh - 4, self.msg, AMBER, self.fs(11))

    def paint_header(self, hh):
        im = self.img
        W = self.W
        pad = int(W * 0.04)
        self.text(pad, hh / 2 + self.fs(15) / 3, PAGE_TITLES[self.page], FG, self.fs(15), 1)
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
        for k in range(3):
            cx = W / 2 + (k - 1) * r * 5
            col = OFF
            if k == self.page:
                col = ACC
            im.ellipse((cx - r, y0 + dh / 2 - r, cx + r, y0 + dh / 2 + r), fill=col)
            self.hit(cx - r * 2, y0 - dh, cx + r * 2, self.H, lambda s=self, k=k: s.goto(k))

    def paint_home(self, y0, y1):
        im = self.img
        W = self.W
        bh = y1 - y0
        con = self.b.connected()
        cy = y0 + int(bh * 0.22)
        r = int(min(W * 0.19, bh * 0.13))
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
            self.ctext(cx - r * 2, cx + r * 2, cy + r + self.fs(16), t, FG, self.fs(14), 1)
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
        self.ctext(0, W, cy + r + self.fs(16) + self.fs(18), t, SUB, self.fs(11))
        # noise dial
        R = int(min(W * 0.30, bh * 0.17))
        dcx = W / 2
        dcy = y0 + int(bh * 0.67)
        nc = self.b.info["nc"]
        fill = ACC
        tc = ONACC
        l1 = u"NOISE"
        l2 = u"--"
        l3 = u"tap to cycle"
        for k in range(3):
            if CHIPS[k] == nc:
                l2 = CHIP_NAMES[k]
                l3 = u"tap: " + self.nc_next_name()
        if not con:
            fill = OFF
            tc = FG
            l1 = u"OFFLINE"
            l2 = u"Connect"
            l3 = u"tap to connect"
        im.ellipse((dcx - R, dcy - R, dcx + R, dcy + R), fill=fill)
        self.ctext(dcx - R, dcx + R, dcy - R / 3, l1, tc, self.fs(10), 1)
        self.ctext(dcx - R, dcx + R, dcy + R / 8, l2, tc, self.fs(18), 1)
        self.ctext(dcx - R, dcx + R, dcy + R / 2, l3, tc, self.fs(9))
        if self.keymode:
            im.ellipse((dcx - R - 3, dcy - R - 3, dcx + R + 3, dcy + R + 3), outline=FG, width=2)
        self.hit(dcx - R, dcy - R, dcx + R, dcy + R, self.do_noise)
        self.ctext(0, W, dcy + R + self.fs(15), u"ANC > Ambient > Off", SUB, self.fs(10))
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
        th = int(bh * 0.14)
        for i in range(6):
            x = pad + (i % 2) * (tw_ + pad)
            y = y0 + pad + (i / 2) * (th + pad)
            sel = (i == self.eq)
            bg = CARD
            tc = FG
            if sel:
                bg = ACC
                tc = ONACC
            im.rectangle((x, y, x + tw_, y + th), fill=bg)
            if self.keymode and self.hl[1] == i:
                im.rectangle((x, y, x + tw_, y + th), outline=FG, width=2)
            self.text(x + pad, y + th - pad, EQ_NAMES[i], tc, self.fs(12), 1)
            self.hit(x, y, x + tw_, y + th, lambda s=self, i=i: s.do_eq(i))
        ty = y0 + pad + 3 * (th + pad)
        rh = int(bh * 0.1)
        for j in range(2):
            kind = TOGGLES[j][0]
            y = ty + j * (rh + pad / 2)
            im.rectangle((pad, y, W - pad, y + rh), fill=CARD)
            if self.keymode and self.hl[1] == 6 + j:
                im.rectangle((pad, y, W - pad, y + rh), outline=FG, width=2)
            self.text(pad * 2, y + rh / 2 + self.fs(13) / 3, TOGGLES[j][1], FG, self.fs(13))
            self.switch(W - pad * 2, y + rh / 2, rh, self.flags[kind])
            self.hit(pad, y, W - pad, y + rh, lambda s=self, k=kind: s.do_flag(k))

    def switch(self, rx, cy, rh, on):
        im = self.img
        w = int(rh * 1.0)
        h = int(rh * 0.5)
        x = rx - w
        y = cy - h / 2
        bg = OFF
        if on:
            bg = ACC
        im.rectangle((x, y, x + w, y + h), fill=bg)
        k = h - 4
        if on:
            im.rectangle((x + w - k - 2, y + 2, x + w - 2, y + 2 + k), fill=FG)
        else:
            im.rectangle((x + 2, y + 2, x + 2 + k, y + 2 + k), fill=SUB)

    def paint_find(self, y0, y1):
        im = self.img
        W = self.W
        bh = y1 - y0
        pad = int(W * 0.04)
        R = int(min(W * 0.30, bh * 0.19))
        cx = W / 2
        cy = y0 + int(bh * 0.28)
        im.ellipse((cx - R - R / 4, cy - R - R / 4, cx + R + R / 4, cy + R + R / 4), outline=LINE, width=2)
        im.ellipse((cx - R, cy - R, cx + R, cy + R), fill=ACC)
        t = u"START"
        if self.ringing:
            t = u"STOP"
        self.ctext(cx - R, cx + R, cy + self.fs(20) / 3, t, ONACC, self.fs(20), 1)
        if self.keymode and self.hl[2] == 0:
            im.ellipse((cx - R - R / 3, cy - R - R / 3, cx + R + R / 3, cy + R + R / 3), outline=FG, width=2)
        self.hit(cx - R, cy - R, cx + R, cy + R, self.do_find)
        st = u"Tap to ring both buds"
        if self.ringing:
            st = u"Ringing both buds"
        ty = cy + R + R / 4 + self.fs(18)
        self.ctext(0, W, ty, st, FG, self.fs(14), 1)
        self.ctext(0, W, ty + self.fs(16), u"Take the buds out of your ears", SUB, self.fs(10))
        self.ctext(0, W, ty + self.fs(28), u"first. It is loud.", SUB, self.fs(10))
        pw = (W - pad * 3) / 2
        ph = int(bh * 0.085)
        py = y0 + int(bh * 0.72)
        for i in range(3):
            kind = PILLS[i][0]
            x = pad + (i % 2) * (pw + pad)
            y = py + (i / 2) * (ph + pad)
            bg = OFF
            tc = FG
            if self.flags[kind]:
                bg = ACC
                tc = ONACC
            im.rectangle((x, y, x + pw, y + ph), fill=bg)
            if self.keymode and self.hl[2] == 1 + i:
                im.rectangle((x, y, x + pw, y + ph), outline=FG, width=2)
            self.ctext(x, x + pw, y + ph / 2 + self.fs(11) / 3, PILLS[i][1], tc, self.fs(11), 1)
            self.hit(x, y, x + pw, y + ph, lambda s=self, k=kind: s.do_flag(k))

    def paint_pick(self):
        im = self.img
        W, H = self.canvas.size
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
        try:
            p = ev["pos"]
        except:
            p = self.p1
        if p is None:
            return
        if t == K_DOWN:
            self.p0 = p
            self.p1 = p
        elif t == K_DRAG:
            self.p1 = p
        else:
            if self.p0 is None or self.busy:
                self.p0 = None
                return
            self.keymode = 0
            dx = p[0] - self.p0[0]
            dy = p[1] - self.p0[1]
            self.p0 = None
            if abs(dx) > self.W / 5 and abs(dx) > abs(dy):
                if dx < 0:
                    self.goto((self.page + 1) % 3)
                else:
                    self.goto((self.page + 2) % 3)
            elif abs(dx) < self.W / 12 and abs(dy) < self.W / 12:
                self.tap(p[0], p[1])

    def tap(self, x, y):
        if self.pick:
            return
        for h in self.hits:
            if x >= h[0] and x <= h[2] and y >= h[1] and y <= h[3]:
                self.defer(h[4])
                return

    def goto(self, k):
        self.page = k
        self.redraw()

    def overflow(self):
        names = [u"Connect", u"Refresh battery", u"Set up new buds", u"Pair with buds",
                 u"Forget buds", u"Buds address", u"RFCOMM channel", u"About"]
        fns = [self.connect, self.refresh, self.setup_menu, self.pair_now,
               self.forget, self.set_addr, self.set_chan, self.about]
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
        self.page = (self.page + d + 3) % 3
        self.redraw()

    def key_move(self, d):
        self.keymode = 1
        if self.pick:
            t, it, i, c = self.pick
            self.pick = (t, it, (i + d + len(it)) % len(it), c)
            self.redraw()
            return
        n = [1, 8, 4][self.page]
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
            self.do_noise()
        elif self.page == 1:
            if h < 6:
                self.do_eq(h)
            else:
                self.do_flag(TOGGLES[h - 6][0])
        elif h == 0:
            self.do_find()
        else:
            self.do_flag(PILLS[h - 1][0])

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

    def do_flag(self, kind):
        if not self.need():
            return
        v = not self.flags[kind]
        self.flags[kind] = v
        n = 0
        if v:
            n = 1
        try:
            if kind == "touch":
                self.b.send(MSG_LOCK, chr(n) + chr(n) * 6)
            elif kind == "voice":
                self.b.send(MSG_VOICE, chr(n))
            elif kind == "seamless":
                self.b.send(MSG_SEAMLESS, chr(n))
            elif kind == "dtap":
                self.b.send(MSG_DTAP, chr(n))
            elif kind == "amp":
                self.b.send(MSG_AMPLIFY, chr(n))
        except:
            import sys
            log("flag error %s" % str(sys.exc_info()[1]))
        self.after_send()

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

    def touch_row(self, i):
        kind = self.rows[i][0]
        if not self.need():
            return
        if kind == "eq":
            self.show_pick(u"Equalizer", EQ_NAMES, self.eq, self.eq, self.do_eq)
        elif kind == "find":
            self.do_find()
        else:
            self.do_flag(kind)

    def connect(self):
        try:
            self.busy = 1
            self.b.close()
            if self.b.addr is None:
                self.set_addr()
            if self.b.addr is None:
                self.busy = 0
                return
            self.note(u"Connecting...")
            if not self.b.connect(self.note):
                if self.b.not_paired:
                    self.msg = u"Not paired: Options > Set up buds"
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

    def setup_menu(self):
        self.found_once = 0
        self.setup()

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
                self.msg = u"Not paired: Options > Set up buds"
                self.redraw()
        if not self.b.connected() and self.b.addr and not self.pick and not self.busy:
            self.busy = 1
            try:
                if self.b.connect(self.note):
                    self.msg = u""
                elif self.b.not_paired:
                    self.msg = u"Not paired: Options > Set up buds"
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
        if not self.b.addr:
            self.setup()
        self.timer.after(1, self.tick)
        self.lock.wait()


def main():
    App().run()
    appuifw.app.set_exit()
