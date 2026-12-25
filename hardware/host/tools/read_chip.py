#!/usr/bin/env python3
"""Read-only look at a host board plugged in by its FW port (system Python with pyusb).

    python3 hardware/host/tools/read_chip.py

Prints the boot ROM's version (4 = chip revision A4), the package, the OTP rows that hold the boot and
security settings, and whether samples of the flash are blank. Only PICOBOOT commands with bit 7 set, device
to host, are sent: 0x84 READ, 0x8B GET_INFO, 0x8C OTP_READ. Nothing is written, erased, executed or rebooted.
A flash that reads all ff is blank or does not answer: only writing to it tells the two apart.
"""
import collections
import struct

import usb.core
import usb.util

MAGIC = 0x431FD10B
d = usb.core.find(idVendor=0x2E8A, idProduct=0x000F)
assert d is not None, "no RP2350 in BOOTSEL"
cfg = d.get_active_configuration()
i = [x for x in cfg if x.bInterfaceClass == 0xFF][0]
print("bcdDevice %04x, interfaces %s" % (d.bcdDevice, [(x.bInterfaceNumber, hex(x.bInterfaceClass)) for x in cfg]))
usb.util.claim_interface(d, i.bInterfaceNumber)
out = [e for e in i if not e.bEndpointAddress & 0x80][0]
inn = [e for e in i if e.bEndpointAddress & 0x80][0]
tok = 0
def reset():
    for e in (out, inn):
        try: d.clear_halt(e)
        except usb.core.USBError: pass
    d.ctrl_transfer(0x41, 0x41, 0, i.bInterfaceNumber, None)          # PICOBOOT interface reset
def cmd(c, n, args):
    global tok
    assert c & 0x80, "write direction refused"
    tok += 1
    out.write(struct.pack("<IIBBHI", MAGIC, tok, c, len(args), 0, n) + args.ljust(16, b"\0"), 3000)
    buf = b""
    while len(buf) < n:
        b = bytes(inn.read(min(n - len(buf), 4096), 3000)); buf += b
        if len(b) % 64: break
    out.write(b"", 3000)
    return buf
def status():
    s = bytes(d.ctrl_transfer(0xC1, 0x42, 0, i.bInterfaceNumber, 16)); return struct.unpack("<IIBB", s[:10])
def tried(name, f):
    try: return f()
    except usb.core.USBError as e:
        print("%s: refused (%s), status %s" % (name, e, status())); reset()
reset()
def show_rom():
    r = cmd(0x84, 4, struct.pack("<II", 0x10, 4)); print("bootrom magic %r, version byte %d" % (r[:3], r[3]))
tried("rom", show_rom)
def info(flag, name):
    r = cmd(0x8B, 256, struct.pack("<BBHIII", 1, 0, 0, flag, 0, 0)); w = struct.unpack("<%dI" % (len(r) // 4), r)
    n = w[0]; print("%-14s words %d: flags 0x%x" % (name, n, w[1] if n else 0), [hex(x) for x in w[2:1 + n]] if name != "chip" else "package_sel %d (unique id left out)" % w[2])
for f, n in ((1, "chip"), (2, "critical"), (4, "cpu"), (8, "flash dev info"), (0x40, "boot info")):
    tried(n, lambda: info(f, n))
def otp(row, count, name):
    r = cmd(0x8C, 2 * count, struct.pack("<HHB", row, count, 1)); print("otp %-22s row 0x%03x:" % (name, row), " ".join("%04x" % x for x in struct.unpack("<%dH" % count, r)))
for r, c, n in ((0x054, 1, "FLASH_DEVINFO"), (0x055, 1, "FLASH_PART_SLOT_SIZE"), (0x059, 1, "USB_BOOT_FLAGS")):
    tried(n, lambda: otp(r, c, n))
def otpraw(row, count, name):
    r = cmd(0x8C, 4 * count, struct.pack("<HHB", row, count, 0)); print("otp %-22s row 0x%03x:" % (name, row), " ".join("%06x" % x for x in struct.unpack("<%dI" % count, r)))
for r, c, n in ((0x038, 8, "CRIT0 copies"), (0x040, 8, "CRIT1 copies"), (0x048, 3, "BOOT_FLAGS0"), (0x04B, 3, "BOOT_FLAGS1")):
    tried(n, lambda: otpraw(r, c, n))
def flash(a, n):
    r = cmd(0x84, n, struct.pack("<II", a, n)); c = collections.Counter(r)
    print("flash 0x%08x +%d: %s first %s" % (a, n, "blank (all ff)" if set(r) == {0xFF} else "%d different bytes" % len(c), r[:16].hex()))
for a in (0x10000000, 0x10001000, 0x100FF000, 0x101FF000, 0x10200000, 0x103FF000):
    tried("flash %x" % a, lambda: flash(a, 4096))
usb.util.release_interface(d, i.bInterfaceNumber)
