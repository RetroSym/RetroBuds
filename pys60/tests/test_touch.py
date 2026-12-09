# PC stub test (python3 -I tests/test_touch.py). Fakes appuifw/graphics/key_codes the way
# PyS60 2.0 documents them (pointer events: dict with 'type','modifiers','pos';
# EButton1Down/EDrag/EButton1Up in key_codes) and the 1.4.5 case (no pointer constants).
import sys, types, os
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HERE, '..', 'rbuds_app.py')).read()


class A:
    def __init__(s, *a, **k): pass
    def __getattr__(s, n): return A()
    def __call__(s, *a, **k): return A()


def load(dim, pointer, touch_enabled):
    for m in ('appuifw', 'e32', 'graphics', 'key_codes', 'socket', 'imp', 'sysinfo'):
        sys.modules[m] = types.ModuleType(m)
    ui = sys.modules['appuifw']
    class C:
        size = dim
        def __init__(s, **k): s.k = k
        def bind(s, *a): pass
        def blit(s, i): pass
    class I:
        def __init__(s, z): s.size = z
        def __getattr__(s, n): return lambda *a, **k: None
    ui.app = types.SimpleNamespace(); ui.Canvas = C; ui.note = lambda *a: None
    ui.popup_menu = lambda items, t: 2
    if touch_enabled is not None:
        ui.touch_enabled = lambda: touch_enabled
    g = sys.modules['graphics']; g.Image = types.SimpleNamespace(new=I); g.FONT_BOLD = 1
    k = sys.modules['key_codes']
    for n in ('Up', 'Down', 'Left', 'Right'): setattr(k, 'EKey%sArrow' % n, 1)
    k.EKeySelect = 1
    if pointer:
        k.EButton1Down, k.EButton1Up, k.EDrag = 10, 11, 12
    sys.modules['e32'].Ao_lock = sys.modules['e32'].Ao_timer = A
    s = sys.modules['socket']; s.socket = s.AF_BT = s.SOCK_STREAM = s.BTPROTO_RFCOMM = s.bt_discover = A()
    sys.modules['imp'].load_dynamic = lambda *a: 1 / 0
    sys.modules['sysinfo'].display_pixels = lambda: dim
    ns = {'unicode': str}
    exec(compile(SRC, 'rbuds_app.py', 'exec'), ns)
    ns['log'] = lambda m: None
    a = ns['App'](); sent = []
    a.b.connected = lambda: 1; a.b.send = lambda *x: sent.append(x)
    a.defer = lambda fn: fn()
    return ns, a, sent


for dim in ((240, 320), (360, 640)):
    W, H = dim
    ns, a, sent = load(dim, 1, None)
    ev = lambda t, p, a=a: a.canvas.k['event_callback']({"type": t, "modifiers": 0, "pos": p})
    for pg in range(3):
        a.page = pg; a.keymode = 1; a.redraw()
    a.page = 0; a.keymode = 0; a.redraw()
    a.b.info["nc"] = 1
    ev(10, (W // 2, int(H * 0.67))); ev(11, (W // 2, int(H * 0.67)))
    assert sent[-1][1] == chr(2), sent                      # tap dial: ANC -> Ambient
    a.canvas.k['event_callback']({"type": 99, "keycode": 5, "scancode": 5, "modifiers": 0})  # key event ignored
    ev(10, (int(W * .8), H // 2)); ev(12, (int(W * .3), H // 2)); ev(11, (int(W * .3), H // 2))
    assert a.page == 1                                      # swipe left
    a.redraw()
    ev(10, (int(W * .7), int(H * .2))); ev(11, (int(W * .7), int(H * .2)))
    n = len(sent)
    ev(10, (int(W * .2), int(H * .15))); ev(11, (int(W * .2), int(H * .15)))
    assert len(sent) == n + 1                               # EQ tile tap sends
    a.key_side(1); assert a.page == 2
    a.key_side(1); assert a.page == 0
    n = len(sent); a.key_sel(); assert len(sent) == n + 1    # keys still work
    print(dim, 'pointer ok')

# 1.4.5: no pointer constants, must load and ignore events; touch_enabled absent
ns, a, sent = load((240, 320), 0, None)
a.canvas.k['event_callback']({"type": 1, "keycode": 1}); a.redraw()
assert ns['TOUCH'] == 0 and ns['K_DOWN'] is None
# 2.0 on a non-touch phone: touch_enabled() False, small screen
ns, a, sent = load((240, 320), 1, False); assert ns['TOUCH'] == 0
ns, a, sent = load((240, 320), 1, True); assert ns['TOUCH'] == 1
print('fallbacks ok')
