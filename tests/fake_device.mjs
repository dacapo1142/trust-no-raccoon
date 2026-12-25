// A WebUSB device that answers like the RP2350's boot loader. The flash behaves like flash: writing only clears bits.
const reply = (bytes) => ({ status: "ok", data: new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength) });

export class FakeDevice {
  constructor(size, { piece = 1 << 20, qfn80 = false } = {}) {
    Object.assign(this, { opened: false, configuration: null, flash: new Uint8Array(size).fill(0xff), piece, qfn80, exclusive: 0, claimed: null, gone: false, log: [] });
    this.halted = { in: false, out: false }; this.state = "command"; this.status = [0, 0, 0];
  }
  #here() { if (this.gone) throw new Error("The device was disconnected."); if (!this.opened) throw new Error("not open"); }
  async open() { this.opened = true; }
  async close() { this.opened = false; }
  async selectConfiguration() {
    this.configuration = { interfaces: [
      { interfaceNumber: 0, alternates: [{ interfaceClass: 8, endpoints: [{ type: "bulk", direction: "in", endpointNumber: 1 }, { type: "bulk", direction: "out", endpointNumber: 2 }] }] },
      { interfaceNumber: 1, alternates: [{ interfaceClass: 255, endpoints: [{ type: "bulk", direction: "out", endpointNumber: 3 }, { type: "bulk", direction: "in", endpointNumber: 4 }] }] }] };
  }
  async claimInterface(n) { if (n !== 1) throw new Error("the drive's interface belongs to the system"); this.claimed = n; }
  async clearHalt(direction) { this.#here(); this.halted[direction] = false; return { status: "ok" }; }
  async controlTransferOut(s) { this.#here(); if (s.request !== 0x41 || s.index !== 1) return { status: "stall" }; this.halted = { in: false, out: false }; this.state = "command"; return { status: "ok" }; }
  async controlTransferIn(s) {
    this.#here(); if (s.request !== 0x42 || s.index !== 1) return { status: "stall" };
    const v = new DataView(new ArrayBuffer(16)); v.setUint32(0, this.status[0], true); v.setUint32(4, this.status[1], true); v.setUint8(8, this.status[2]);
    return { status: "ok", data: v };
  }
  #stall(code) { this.status[1] = code; this.halted = { in: true, out: true }; return { status: "stall" }; }
  async transferOut(endpoint, data) {
    this.#here(); if (endpoint !== 3 || this.claimed !== 1) throw new Error("wrong endpoint");
    if (this.halted.out) return { status: "stall" };
    const b = new Uint8Array(data.buffer ? data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength) : data);
    if (this.state === "ack out") { if (b.length) return this.#stall(8); this.state = "command"; return { status: "ok" }; }
    if (this.state === "data out") {
      if (b.length !== this.length) return this.#stall(3);
      for (let i = 0; i < b.length; i++) this.flash[this.at + i] &= b[i];
      this.state = "ack in"; return { status: "ok" };
    }
    if (this.state !== "command" || b.length !== 32) throw new Error(`out of turn: ${b.length} bytes in state ${this.state}`);
    const v = new DataView(b.buffer), id = b[8], size = b[9], length = v.getUint32(12, true), a = v.getUint32(16, true), n = v.getUint32(20, true);
    if (v.getUint32(0, true) !== 0x431fd10b) return this.#stall(8);
    this.status = [v.getUint32(4, true), 0, id]; this.log.push(id);
    const flash = a - 0x10000000, sizes = { 0x01: 1, 0x03: 8, 0x84: 8, 0x05: 8, 0x06: 0, 0x8b: 16 };
    if (!(id in sizes)) return this.#stall(1);
    if (size !== sizes[id]) return this.#stall(2);
    if ([0x84, 0x05].includes(id) && length !== n) return this.#stall(3);
    if ([0x01, 0x03, 0x06].includes(id) && length) return this.#stall(3);
    this.state = "ack in";
    if (id === 0x01) this.exclusive = b[16];
    if (id === 0x03 || id === 0x05) {
      const unit = id === 0x03 ? 4096 : 256;
      if (flash < 0 || flash + n > this.flash.length) return this.#stall(4);
      if (flash % unit || n % unit) return this.#stall(5);
      if (id === 0x03) this.flash.fill(0xff, flash, flash + n); else Object.assign(this, { state: "data out", at: flash, length });
    }
    if (id === 0x84) {
      if (a === 0x10 && n === 4) this.answer = Uint8Array.of(0x4d, 0x75, 2, 4);
      else if (flash >= 0 && flash + n <= this.flash.length) this.answer = this.flash.slice(flash, flash + n);
      else return this.#stall(4);
      this.state = "data in";
    }
    if (id === 0x8b) { const w = new Uint32Array(length / 4); w.set([4, 1, this.qfn80 ? 0 : 1, 0x1234, 0x5678]); this.answer = new Uint8Array(w.buffer); this.state = "data in"; }
    return { status: "ok" };
  }
  async transferIn(endpoint, length) {
    this.#here(); if (endpoint !== 4) throw new Error("wrong endpoint");
    if (this.halted.in) return { status: "stall" };
    if (this.state === "ack in") { this.state = "command"; return reply(new Uint8Array(0)); }
    if (this.state !== "data in") throw new Error(`nothing to read in state ${this.state}`);
    const part = this.answer.slice(0, Math.min(length, this.piece)); this.answer = this.answer.slice(part.length);
    if (!this.answer.length) this.state = "ack out";
    return reply(part);
  }
}
