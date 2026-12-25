#!/usr/bin/env python3
"""Every page as the firmware draws it, on this computer: pages.png. The words are the public test vector."""
import ctypes as C, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); lib = os.path.join(tempfile.mkdtemp(), "ui.dylib")
subprocess.run(["clang", "-shared", "-fPIC", "-O1", "-Wall", "-Wextra", "-fsanitize=undefined", "-fsanitize-trap=undefined", "-DHOST_TEST", "-o", lib, HERE + "/core.c", HERE + "/qr.c", HERE + "/ui.c"], check=True)
L = C.CDLL(lib); u, f, b = C.c_uint, C.c_float, C.c_bool; FB = (C.c_uint8 * 12000).in_dll(L, "fb")
class A(C.Structure): _fields_ = [("mean_v", f), ("sd_mv", f), ("off_mv", f), ("clipped", f), ("fresh", f), ("fresh_lo", f), ("run", u), ("common", u), ("ok", b)]
class B(C.Structure): _fields_ = [("ones", f), ("entropy", f), ("run", u), ("ok", b)]
class HC(C.Structure): _fields_ = [("khz", f), ("jitter_ns", f), ("lo", u), ("hi", u), ("ok", b)]
class R(C.Structure): _fields_ = [("state", C.c_uint8 * 4), ("a", A), ("b", B), ("c", HC), ("m_bits", u), ("m_retries", u), ("vhv", f), ("vsys", f)]
r = R((2, 2, 1, 0), A(1.64, 391.2, .62, 0, .96, .86, 2, 5, True), B(.508, .8771, 5, True), HC(41.77, 1.21, 1, 2, True), 3072, 0, 16.32, 5.19)
def grab(): return Image.fromarray(np.unpackbits(np.frombuffer(bytes(FB), np.uint8).reshape(240, 50), axis=1) * 255)
P = []
def page(fn, *a, then=None): getattr(L, fn)(*a); (then and then()); P.append(grab())
z = C.create_string_buffer(b"\0" * 32, 32); ix = (C.c_uint16 * 24)(); L.bip39(z, ix)
page("ui_warning"); page("ui_start", b(False)); page("ui_collect", C.byref(r), then=lambda: L.ui_progress(u(30), u(64))); page("ui_words", ix); page("ui_qr", ix)
wide = (C.c_uint16 * 24)(*[open(HERE + "/english.txt").read().split().index(w) for w in (["mosquito", "umbrella", "mushroom", "wealth"] * 6)]); page("ui_words", wide)
k = C.create_string_buffer(bytes(range(128)), 128); page("ui_proof", k, C.create_string_buffer(bytes(x ^ (x + 32) ^ (x + 64) ^ (x + 96) for x in range(32)), 32)); page("ui_values", C.byref(r))
r.state = (C.c_uint8 * 4)(2, 2, 2, 3); r.a.sd_mv = 3; page("ui_failed", C.byref(r)); page("ui_broken", C.c_char_p(b"word list"))
s = Image.new("L", (2 * 410 + 10, 5 * 250 + 10), 128)
for i, im in enumerate(P): s.paste(im, (10 + 410 * (i % 2), 10 + 250 * (i // 2)))
s.save(sys.argv[1] if len(sys.argv) > 1 else HERE + "/pages.png")
