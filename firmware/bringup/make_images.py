#!/usr/bin/env python3
"""images.h and test-images.png: the test pictures for the display, 400 x 240, 1 = white, first bit = left pixel."""
import os
import matplotlib
from PIL import Image, ImageDraw, ImageFont
# free fonts, as in ../app/make_assets.py: DejaVu comes with matplotlib, Noto Sans CJK with PrusaSlicer
MONO = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data/fonts/ttf/DejaVuSansMono.ttf")
HAN = "/Applications/Original Prusa Drivers/PrusaSlicer.app/Contents/Resources/fonts/NotoSansCJK-Regular.ttc"
W, H = 400, 240
def font(size, mono=False): return ImageFont.truetype(MONO, size) if mono else ImageFont.truetype(HAN, size, index=3)
def blank(c=1): im = Image.new("1", (W, H), c); d = ImageDraw.Draw(im); d.fontmode = "1"; return im, d
pics = []
im, d = blank()                                                # 0: which way up, are the outermost pixels there
d.rectangle((0, 0, W - 1, H - 1), outline=0); d.rectangle((3, 3, W - 4, H - 4), outline=0)
for t, x, y, a in (("左上", 10, 8, "la"), ("右上", W - 10, 8, "ra"), ("左下", 10, H - 10, "ld"), ("右下", W - 10, H - 10, "rd")): d.text((x, y), t, font=font(22), fill=0, anchor=a)
logo = Image.open("../../hardware/host/logo.png").convert("L").crop((0, 112, 1010, 598))   # first cell of the sheet: black on white
ImageDraw.Draw(logo).rectangle((500, 0, 1010, 90), fill=255)                                                    # without its caption
logo = logo.crop(logo.point(lambda v: 0 if v > 128 else 255).getbbox()); logo = logo.resize((300, round(300 * logo.height / logo.width)), Image.LANCZOS)
im.paste(logo.point(lambda v: 255 if v > 128 else 0).convert("1"), ((W - logo.width) // 2, (H - logo.height) // 2))
pics.append(("orientation", im))
im, d = blank(); d.text((8, 0), "測試用，不是真的助憶詞", font=font(15), fill=0); d.line((0, 23, W, 23), fill=0)     # 1: the page of 24 words
for i, w in enumerate(["abandon"] * 23 + ["art"]):             # the public BIP39 test vector for all-zero entropy
    d.text((6 + 133 * (i // 8), 28 + 26 * (i % 8)), "%2d %s" % (i + 1, w), font=font(17, True), fill=0)
pics.append(("words", im))
im, d = blank()                                                # 2: single-pixel lines and chequers, for missing rows and columns
for x in range(0, W // 2, 2): d.line((x, 0, x, H // 2 - 1), fill=0)
for y in range(0, H // 2, 2): d.line((W // 2, y, W - 1, y), fill=0)
for y in range(H // 2, H):
    for x in range(W): im.putpixel((x, y), (x + y) % 2 if x < W // 2 else (x // 8 + y // 8) % 2)
pics.append(("lines", im)); pics.append(("black", blank(0)[0])); pics.append(("white", blank(1)[0]))
with open("images.h", "w") as f:
    f.write("// written by make_images.py\n#define N_IMAGES %d\nstatic const char *const image_name[] = {%s};\nstatic const uint8_t image[N_IMAGES][240][50] = {\n" % (len(pics), ", ".join('"%s"' % n for n, _ in pics)))
    for n, im in pics:
        b = im.tobytes(); assert len(b) == 50 * 240; f.write("{" + ",\n".join("{" + ",".join("%d" % v for v in b[r * 50:r * 50 + 50]) + "}" for r in range(240)) + "},\n")
    f.write("};\n")
s = Image.new("L", (W * 3 + 40, H + 20), 128)
for i, (n, im) in enumerate(pics[:3]): s.paste(im.convert("L"), (10 + i * (W + 10), 10))
s.save("test-images.png")
