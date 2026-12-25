<img src="docs/logo.svg" alt="" width="110" align="right">

# trust-no-raccoon

[繁體中文](README.zh-Hant.md)

**Don't trust this repo. Audit it. Better still, build your own.**

An offline device that makes BIP39 seed words from four noise sources: schematic, board, firmware and enclosure.

> **Proof of concept.** One board has been built and works. The entropy was [assessed by the project itself](firmware/entropy/README.md) (in Chinese) on that one board, there has been no third-party audit, and the enclosure has not been printed yet. Do not keep real funds on seed words it makes.

## Why the raccoon looks evil

In October 2026, some Ledger hardware wallets sold by an authorised reseller in Southeast Asia turned out to [hold a hidden implant](https://www.helpnetsecurity.com/2026/10/12/ledger-wallets-compromised-via-hardware-implant/): a small board under the display that, by the account of a buyer who opened one, read the seed words off the screen and sent them out through its own LTE chip and eSIM. That wallet had come in intact shrink wrap and passed the official genuineness check, the buyer says. Ledger says its own systems and direct sales were not compromised; on-chain researchers put the losses at over 93 million dollars, a figure Ledger has not confirmed.

People trusted a name. So this project has a name and a face that ask you not to.

**The concept to be proved** is that you can have an AI make working hardware and firmware for you, from nothing. This device is one example. The goal is not that you use it, but that you make your own.

## How to use this repo

From best to worst:

1. **Take only the idea** and build the rest yourself.
2. **Change it.** Your own firmware, your own circuit, your own parts.
3. **Use it as it is, but check everything.** Let an AI of your choice audit every file, build the firmware yourself, order the boards yourself. The implant above would work just as well in this device, if somebody else built it for you.
4. **Flash the released file** from the [web page](https://dacapo1142.github.io/trust-no-raccoon/) or the [release page](https://github.com/dacapo1142/trust-no-raccoon/releases). Good for trying the board. It means trusting the raccoon, so this firmware starts with a warning every time. There is a switch that turns the warning off. It is in the source, and nowhere else: whoever reads the code will find it.

Everything this repo says about itself is a claim too, including "reviewed", "tested" and the entropy figures. An audit that finds nothing is no proof either; use a different AI from the one that wrote the code if you can, since it may share its blind spots.

Good places to start looking:

| Question | Where |
|---|---|
| Do the words come from the noise, and only from it? | `firmware/app/app.c`, `firmware/app/core.c` |
| Is the released file really built from this source? | build it, compare with `docs/firmware/` and with what `.github/workflows/firmware.yml` builds on GitHub |
| Do the manufacturing files match the schematic? | `hardware/host/` |
| Is there a part on the board that is not in the schematic? | the board in your hand |
| Is the web page honest? | `docs/app.js`, `docs/picoboot.js` |
| Do the entropy figures hold? | `firmware/entropy/`, with your own recordings |

![The board, display side](hardware/host/render-bottom.png)

## How it works

- **Four sources, mixed with XOR.** Avalanche noise, thermal noise, the jitter of an oscillator, and the random number generator inside the RP2354A. Each one is health-tested and hashed on its own; the result is as good as the best of them. If any source fails its test, no words are shown.
- **No way out.** No radio, no battery, and the release firmware has no USB or serial code and never writes flash. Words exist in RAM and on the display only, until you hold button B or cut the power.
- **Words, and a QR code.** After the 24 words comes a page with a [SeedQR](https://github.com/SeedSigner/seedsigner/blob/dev/docs/seed_qr/README.md), for offline signing devices with a camera. It holds the words' numbers in the BIP39 list, four digits each, so a phone shows only digits. They are the seed all the same: never scan it with a phone.
- **You can check it.** The proof page shows the four values and their XOR, so the words can be recomputed by hand. The build is reproducible, the chip's read-back is left open, and there is no secure boot to trust.
- **Two USB-C ports.** PWR only supplies power; its data lines are not connected. FW is for flashing: while it has power, the chip stays in its ROM boot loader and the firmware does not run.

## Flash and verify

Build it yourself: [firmware/README.md](firmware/README.md). With the same compiler version the result is the same file, bit for bit. GitHub builds it as well, for every change: the files on the [release page](https://github.com/dacapo1142/trust-no-raccoon/releases) come from there, and the build fails if they differ from the ones in `docs/firmware/`.

To try the released file, open the [web flasher](https://dacapo1142.github.io/trust-no-raccoon/) in Chrome or Edge on a computer, or drop the UF2 file onto the `RP2350` drive. The page can also flash the file you built. It erases the whole flash, writes the firmware and reads the whole flash back, but a web page can lie about its own result: check with `picotool save`, as the page explains.

## What is in here

| Folder | Content |
|---|---|
| `docs/` | the web flasher (GitHub Pages) and the released firmware |
| `firmware/app/` | the firmware, its tests on a computer and on the board |
| `firmware/entropy/` | recording and assessing the entropy of the four sources |
| `firmware/bringup/` | test programs for a new board |
| `hardware/host/` | schematic, board and manufacturing files (KiCad 10); generated by the scripts in `tools/` |
| `hardware/enclosure/` | 3D-printed enclosure (OpenSCAD); files to print in `print/` |
| `DESIGN.md` | the design record: decisions, sources, reviews, measurements |
| `tests/` | tests of the web flasher: `node --test tests/*.test.mjs` |

The detailed documents are in Traditional Chinese. The TRNG A circuit runs at about 16 V; read `DESIGN.md` before you touch it.

## Licence

[MIT](LICENSE), hardware included. Third-party material: [THIRD_PARTY.md](THIRD_PARTY.md).
