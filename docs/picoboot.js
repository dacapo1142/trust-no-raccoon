// The RP2350's USB boot loader ("PICOBOOT") over WebUSB. Protocol: RP2350 datasheet, "PICOBOOT interface", and
// boot/picoboot.h of the pico-sdk. Only what this page needs: read, erase and write flash. It never touches the OTP.

export const FLASH = 0x10000000;
export const SECTOR = 4096;
export const PAGE = 256;
export const USB_FILTER = { vendorId: 0x2e8a, productId: 0x000f };      // an RP2350 in BOOTSEL mode

const MAGIC = 0x431fd10b;
const EXCLUSIVE_ACCESS = 0x01, FLASH_ERASE = 0x03, READ = 0x84, WRITE = 0x05, EXIT_XIP = 0x06, GET_INFO = 0x8b;
const IF_RESET = 0x41, IF_CMD_STATUS = 0x42;
const STATUS = ["ok", "unknown command", "invalid command length", "invalid transfer length", "invalid address", "bad alignment",
  "interleaved write", "rebooting", "unknown error", "invalid state", "not permitted", "invalid argument", "buffer too small",
  "precondition not met", "modified data", "invalid data", "not found", "unsupported modification"];

const u32 = (...words) => { const b = new DataView(new ArrayBuffer(4 * words.length)); words.forEach((w, i) => b.setUint32(4 * i, w, true)); return new Uint8Array(b.buffer); };

export class Picoboot {
  constructor(device) { this.device = device; this.token = 1; }

  async open() {
    const d = this.device;
    if (!d.opened) await d.open();
    if (d.configuration === null) await d.selectConfiguration(1);
    const found = d.configuration.interfaces.find((i) => i.alternates[0].interfaceClass === 0xff);
    if (!found) throw new Error("no PICOBOOT interface");
    this.interface = found.interfaceNumber;
    const ends = found.alternates[0].endpoints.filter((e) => e.type === "bulk");
    this.out = ends.find((e) => e.direction === "out").endpointNumber;
    this.in = ends.find((e) => e.direction === "in").endpointNumber;
    await d.claimInterface(this.interface);
    await this.reset();
  }

  async close() {
    try { await this.command(EXCLUSIVE_ACCESS, Uint8Array.of(0)); } catch { /* the device may be gone */ }
    try { await this.device.close(); } catch { /* the same */ }
  }

  #setup(request) { return { requestType: "vendor", recipient: "interface", request, value: 0, index: this.interface }; }

  // Put both endpoints back in order after an error.
  async reset() {
    await this.device.clearHalt("out", this.out);
    await this.device.clearHalt("in", this.in);
    const r = await this.device.controlTransferOut(this.#setup(IF_RESET));
    if (r.status !== "ok") throw new Error("PICOBOOT reset refused");
  }

  async #failed(what) {
    let text = "no status";
    const r = await this.device.controlTransferIn(this.#setup(IF_CMD_STATUS), 16);
    if (r.status === "ok" && r.data.byteLength >= 8) { const code = r.data.getUint32(4, true); text = STATUS[code] ?? `status ${code}`; }
    await this.reset();
    throw new Error(`${what}: ${text}`);
  }

  // One command: 32 bytes out, then its data one way, then an empty packet the other way.
  async command(id, args = new Uint8Array(0), { send = null, receive = 0 } = {}) {
    const what = `command 0x${id.toString(16)}`, d = this.device;
    const head = new Uint8Array(32), v = new DataView(head.buffer);
    v.setUint32(0, MAGIC, true); v.setUint32(4, this.token++, true);
    head[8] = id; head[9] = args.length;
    v.setUint32(12, send ? send.length : receive, true);
    head.set(args, 16);
    if ((await d.transferOut(this.out, head)).status !== "ok") await this.#failed(what);
    if (id & 0x80) {
      const data = new Uint8Array(receive);
      let n = 0;
      while (n < receive) {
        const r = await d.transferIn(this.in, receive - n);
        if (r.status !== "ok") await this.#failed(what);
        if (r.data.byteLength === 0) throw new Error(`${what}: only ${n} of ${receive} bytes came`);
        data.set(new Uint8Array(r.data.buffer, r.data.byteOffset, r.data.byteLength), n);
        n += r.data.byteLength;
      }
      if ((await d.transferOut(this.out, new Uint8Array(0))).status !== "ok") await this.#failed(what);
      return data;
    }
    if (send && (await d.transferOut(this.out, send)).status !== "ok") await this.#failed(what);
    if ((await d.transferIn(this.in, 64)).status !== "ok") await this.#failed(what);
    return null;
  }

  // Keep the computer's own copy of the "RP2350" drive from writing in between.
  async lock() { await this.command(EXCLUSIVE_ACCESS, Uint8Array.of(1)); await this.command(EXIT_XIP); }

  async read(address, length, progress = () => {}) {
    const all = new Uint8Array(length), step = 8 * SECTOR;
    for (let n = 0; n < length; n += step) {
      const k = Math.min(step, length - n);
      all.set(await this.command(READ, u32(address + n, k), { receive: k }), n);
      progress((n + k) / length);
    }
    return all;
  }

  async erase(address, length, progress = () => {}) {
    if (address % SECTOR || length % SECTOR) throw new Error("erase: not whole sectors");
    const step = 16 * SECTOR;                                             // 64 KB, one block of the flash
    for (let n = 0; n < length; n += step) {
      const k = Math.min(step, length - n);
      await this.command(FLASH_ERASE, u32(address + n, k));
      progress((n + k) / length);
    }
  }

  async write(address, bytes, progress = () => {}) {
    if (address % PAGE || bytes.length % PAGE) throw new Error("write: not whole pages");
    for (let n = 0; n < bytes.length; n += SECTOR) {
      const part = bytes.slice(n, n + SECTOR);
      await this.command(WRITE, u32(address + n, part.length), { send: part });
      progress((n + part.length) / bytes.length);
    }
  }

  // What chip this is. The chip's unique number comes along in the answer; it is thrown away here.
  async chip() {
    const rom = await this.read(0x10, 4);
    const info = new DataView((await this.command(GET_INFO, new Uint8Array([1, 0, 0, 0, ...u32(1, 0, 0)]), { receive: 256 })).buffer);
    return { rp2350: rom[0] === 0x4d && rom[1] === 0x75 && rom[2] === 2, romVersion: rom[3], qfn60: info.getUint32(0, true) >= 2 && (info.getUint32(8, true) & 1) === 1 };
  }
}

// A UF2 file as one image from the start of the flash. Blocks for other places than this flash are refused, except the one
// block the pico-sdk puts at 0x10ffff00 against a fault of the first chips, which the boot loader ignores as well.
export function fromUf2(file, flashSize) {
  const v = new DataView(file.buffer, file.byteOffset, file.byteLength), parts = [];
  if (!file.length || file.length % 512) throw new Error("not a UF2 file");
  for (let o = 0; o < file.length; o += 512) {
    if (v.getUint32(o, true) !== 0x0a324655 || v.getUint32(o + 4, true) !== 0x9e5d5157 || v.getUint32(o + 508, true) !== 0x0ab16f30) throw new Error("not a UF2 file");
    const flags = v.getUint32(o + 8, true), at = v.getUint32(o + 12, true), size = v.getUint32(o + 16, true), family = v.getUint32(o + 28, true);
    if (family === 0xe48bff57 && at === 0x10ffff00) continue;
    if (!(flags & 0x2000) || family !== 0xe48bff59) throw new Error("this UF2 file is not for an RP2350 (Arm)");
    if (flags & 1 || at < FLASH || at + size > FLASH + flashSize || size > 476) throw new Error("this UF2 file does not go into the flash");
    parts.push([at - FLASH, file.subarray(o + 32, o + 32 + size)]);
  }
  if (!parts.length) throw new Error("this UF2 file is empty");
  const image = new Uint8Array(Math.max(...parts.map(([at, b]) => at + b.length))).fill(0xff);
  for (const [at, b] of parts) image.set(b, at);
  return image;
}

// The whole flash as it should be: the image, the rest blank.
export function wholeFlash(image, flashSize) {
  if (image.length > flashSize) throw new Error("the file is larger than the flash");
  const all = new Uint8Array(flashSize).fill(0xff);
  all.set(image);
  return all;
}

// "same": the image and nothing else. "extra": the image, and something behind it. "blank", or "different".
export function compare(flash, image) {
  const want = wholeFlash(image, flash.length);
  let first = -1;
  for (let i = 0; i < flash.length; i++) if (flash[i] !== want[i]) { first = i; break; }
  if (first < 0) return { result: "same" };
  if (first >= image.length) return { result: "extra", at: FLASH + first };
  return { result: flash.every((b) => b === 0xff) ? "blank" : "different", at: FLASH + first };
}

export async function sha256(bytes) {
  return [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map((b) => b.toString(16).padStart(2, "0")).join("");
}
