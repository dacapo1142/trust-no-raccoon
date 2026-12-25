"""kicad-cli without the Dock icon.

kicad-cli lies inside KiCad.app, so macOS counts every run of it as the KiCad
application: when the run ends, a KiCad icon shows in the Dock for a moment
and is gone again. A routing run starts kicad-cli more than a hundred times,
and the Dock flickers all the while.

quiet() returns the path of a launcher that macOS treats as a background
tool. It is a small application bundle of its own in ../tools/kicad-cli-quiet:
a copy of the kicad-cli program, links to everything else in KiCad.app, and an
Info.plist with LSUIElement set. KiCad.app itself is not touched. The bundle
is built on first use and again whenever KiCad's own kicad-cli has changed, so
it follows a KiCad update by itself. Delete the folder to get rid of it.

Checked on 2026-11-12 with KiCad 10.0.5: the DRC, with and without schematic
parity, reports the same violations as the plain kicad-cli, and the netlist
export and the 3D render work. Things that did not work: KiCad's Python cannot
run the DRC outside the KiCad window (pcbnew.WriteDRCReport stops at an
assertion in Pgm()), and kicad-cli aborts when it is kept from registering
with the Dock altogether.

Standard library only, so it runs on system Python and on KiCad's.
"""
import os
import plistlib
import shutil
import sys
import tempfile

KICAD = os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents")
PLAIN = os.path.join(KICAD, "MacOS", "kicad-cli")
HOME = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "kicad-cli-quiet")
BUNDLE = os.path.join(HOME, "kicad-cli-quiet.app")
EXE = os.path.join(BUNDLE, "Contents", "MacOS", "kicad-cli")
LEFT_OUT = ("MacOS", "Info.plist", "_CodeSignature", "CodeResources", "PkgInfo")   # not linked into the bundle


def _current():
    """The copy in the bundle is the kicad-cli that KiCad.app has now."""
    try:
        a, b = os.stat(PLAIN), os.stat(EXE)
    except OSError:
        return False
    return a.st_size == b.st_size and int(a.st_mtime) == int(b.st_mtime)


def _build():
    os.makedirs(HOME, exist_ok=True)
    new = tempfile.mkdtemp(prefix="new-", dir=HOME)
    try:
        contents = os.path.join(new, "Contents")
        os.makedirs(os.path.join(contents, "MacOS"))
        for name in os.listdir(KICAD):
            if name not in LEFT_OUT:
                os.symlink(os.path.join(KICAD, name), os.path.join(contents, name))
        for name in os.listdir(os.path.join(KICAD, "MacOS")):
            src, dst = os.path.join(KICAD, "MacOS", name), os.path.join(contents, "MacOS", name)
            if name == "kicad-cli":
                shutil.copy2(src, dst)   # a copy, so that the program's own folder is this bundle
            else:
                os.symlink(src, dst)
        with open(os.path.join(KICAD, "Info.plist"), "rb") as f:
            info = plistlib.load(f)
        info.update(LSUIElement=True, CFBundleIdentifier="org.kicad.kicad-cli-quiet", CFBundleExecutable="kicad-cli",
                    CFBundleName="kicad-cli")
        with open(os.path.join(contents, "Info.plist"), "wb") as f:
            plistlib.dump(info, f)
        if _current():   # another process built it in the meantime
            return
        if os.path.exists(BUNDLE):
            old = tempfile.mkdtemp(prefix="old-", dir=HOME)
            os.rename(BUNDLE, os.path.join(old, "bundle"))
            shutil.rmtree(old, ignore_errors=True)
        os.rename(new, BUNDLE)
    finally:
        shutil.rmtree(new, ignore_errors=True)


def quiet():
    """Path of a kicad-cli that does not show in the Dock, or of the plain one where that cannot be had."""
    if sys.platform != "darwin" or not os.path.exists(PLAIN):
        return PLAIN
    if not _current():
        try:
            _build()
        except OSError:
            pass
    return EXE if _current() else PLAIN


if __name__ == "__main__":
    print(quiet())
