#!/usr/bin/env python3
"""wordlist.h from english.txt, the BIP39 English list; refuses any other content."""
import hashlib, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
b = open("english.txt", "rb").read()
assert hashlib.sha256(b).hexdigest() == "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda"
w = b.decode().split()
assert len(w) == 2048 and max(map(len, w)) == 8
open("wordlist.h", "w").write("// written by make_wordlist.py from english.txt\nstatic const char wordlist[2048][9] = {\n" + "".join("    " + ", ".join('"%s"' % x for x in w[i:i + 8]) + ",\n" for i in range(0, 2048, 8)) + "};\n")
