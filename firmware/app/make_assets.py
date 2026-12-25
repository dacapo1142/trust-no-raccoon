#!/usr/bin/env python3
"""assets.h: the two fonts and the ready-drawn Chinese lines. 1 = black here, the first bit = the left pixel.
Letters: DejaVu Sans Mono (free licence, comes with matplotlib). Chinese: Noto Sans CJK TC (SIL Open Font License 1.1),
only as drawn lines. Its file is not part of this repository: name it as the argument, or have PrusaSlicer installed,
which brings it along. assets.h is, so building the firmware needs neither.

    python3 make_assets.py [NotoSansCJK-Regular.ttc]"""
import os, sys
from PIL import Image, ImageDraw, ImageFont
import matplotlib
os.chdir(os.path.dirname(os.path.abspath(__file__)))
MONO = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data/fonts/ttf/DejaVuSansMono.ttf"); HAN = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else "/Applications/Original Prusa Drivers/PrusaSlicer.app/Contents/Resources/fonts/NotoSansCJK-Regular.ttc"
HAN_TC = next(i for i in range(10) if ImageFont.truetype(HAN, 12, index=i).getname()[0] == "Noto Sans CJK TC")
out = ["// written by make_assets.py: bitmaps, 1 = black, first bit = left pixel", "typedef struct { uint8_t w, h, stride; const uint8_t *bits; } font_t;      // characters 32 to 126", "typedef struct { uint16_t w, h, stride; const uint8_t *bits; } strip_t;"]
def data(name, im):
    b = im.tobytes(); out.append("static const uint8_t %s[%d] = {%s};" % (name, len(b), ",".join(map(str, b))))
def draw(w, h, f):
    im = Image.new("1", (w, h), 0); d = ImageDraw.Draw(im); d.fontmode = "1"; f(d); return im
for name, size in (("font_word", 17), ("font_hex", 15)):
    f = ImageFont.truetype(MONO, size); w = round(f.getlength("0")); up, down = f.getmetrics(); h = up + down
    sheet = Image.new("1", (w, h * 95), 0)
    for i in range(95): sheet.paste(draw(w, h, lambda d: d.text((0, 0), chr(32 + i), font=f, fill=1)), (0, i * h))
    data(name + "_bits", sheet); out.append("static const font_t %s = {%d, %d, %d, %s_bits};" % (name, w, h, (w + 7) // 8, name))
TEXT = [("start", 24, "按 A 產生助憶詞"), ("start_b", 15, "按住 B 兩秒：關螢幕"), ("start_v", 13, "PoC 測試版 0.5，沒有經過第三方審計"), ("rebooted", 13, "上一次程式卡住，自動重新開機過"),
        ("collect", 18, "正在收集亂數，約一分鐘"), ("hands", 15, "收集時請不要碰電路板"), ("src_m", 18, "晶片內建"), ("src_b", 18, "熱雜訊"), ("src_c", 18, "振盪器抖動"), ("src_a", 18, "突崩雜訊"),
        ("wait", 18, "等待"), ("busy", 18, "收集中"), ("pass", 18, "通過"), ("fail", 18, "不合格"),
        ("words", 15, "助憶詞"), ("words_keys", 15, "A：下一頁　B 按住兩秒：清除"), ("qr", 24, "SeedQR"), ("qr_1", 15, "24 個字的編號，"), ("qr_2", 15, "每個字四位數"), ("qr_3", 15, "給離線的錢包掃描"), ("qr_4", 15, "不要用手機掃或拍照"), ("next", 15, "A：下一頁"), ("clear", 15, "B 按住兩秒：清除"),
        ("warn", 24, "不要相信這隻浣熊"), ("warn_1", 18, "你怎麼知道這份韌體沒有後門？"), ("warn_2", 15, "先審查原始碼，再自己編譯、自己燒錄。"), ("warn_3", 15, "讀過原始碼，就會找到關掉這個警告的開關。"), ("warn_ok", 15, "A：我知道風險，繼續"),
        ("proof", 15, "驗算：前四個相 XOR"), ("values", 15, "健康測試的量測值"),
        ("failed", 18, "有來源不合格，沒有產生助憶詞"), ("retry", 15, "A：再試一次　B 按住兩秒：回到開始"), ("broken", 18, "程式自我檢查失敗，不能使用"),
        ("v_a", 15, "突崩雜訊　高壓開、關"), ("v_b", 15, "熱雜訊　每 bit 的熵"), ("v_c", 15, "振盪器　頻率、每週期抖動"), ("v_m", 15, "晶片內建　bit 數、重試次數"), ("v_hv", 15, "高壓、輸入電壓")]
for name, size, t in TEXT:
    f = ImageFont.truetype(HAN, size, index=HAN_TC); x0, y0, x1, y1 = f.getbbox(t); h = round(size * 1.25)       # the font's own line is far higher
    im = Image.new("L", (x1, h), 0); ImageDraw.Draw(im).text((0, (h - (y0 + y1)) // 2), t, font=f, fill=255)
    im = im.point(lambda v: 255 if v > 100 else 0).convert("1"); assert im.width < 400, t               # 100, not 128: thin strokes stay whole
    data("t_%s_bits" % name, im); out.append("static const strip_t t_%s = {%d, %d, %d, t_%s_bits};" % (name, im.width, im.height, (im.width + 7) // 8, name))
logo = Image.open("../../hardware/host/logo.png").convert("L").crop((0, 112, 1010, 598)); ImageDraw.Draw(logo).rectangle((500, 0, 1010, 90), fill=255)     # as in ../bringup/make_images.py
logo = logo.crop(logo.point(lambda v: 0 if v > 128 else 255).getbbox()); logo = logo.resize((230, round(230 * logo.height / logo.width)), Image.LANCZOS)
im = logo.point(lambda v: 0 if v > 128 else 255).convert("1"); data("t_logo_bits", im); out.append("static const strip_t t_logo = {%d, %d, %d, t_logo_bits};" % (im.width, im.height, (im.width + 7) // 8))
open("assets.h", "w").write("\n".join(out) + "\n"); print("assets.h: %d bytes of source" % os.path.getsize("assets.h"))
