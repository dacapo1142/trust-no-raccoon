// The web flasher against a made-up RP2350 that is as strict as the real boot loader: node --test tests/*.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { FLASH, Picoboot, compare, fromUf2, sha256, wholeFlash } from "../docs/picoboot.js";
import { FakeDevice } from "./fake_device.mjs";

const SIZE = 2 * 1024 * 1024, firmware = new URL("../docs/firmware/", import.meta.url);
const release = JSON.parse(readFileSync(new URL("release.json", firmware)));
const bin = new Uint8Array(readFileSync(new URL(release.bin, firmware))), uf2 = new Uint8Array(readFileSync(new URL(release.uf2, firmware)));
const padded = (b) => { const p = new Uint8Array(Math.ceil(b.length / 256) * 256).fill(0xff); p.set(b); return p; };
async function connect(options) { const d = new FakeDevice(SIZE, options), p = new Picoboot(d); await p.open(); return { d, p }; }

test("the release's files belong together", async () => {
  assert.equal(await sha256(bin), release.bin_sha256);
  assert.equal(await sha256(uf2), release.uf2_sha256);
  assert.equal(bin.length, release.bin_bytes);
  assert.deepEqual(fromUf2(uf2, SIZE).subarray(0, bin.length), bin);
  assert.ok(fromUf2(uf2, SIZE).subarray(bin.length).every((b) => b === 0 || b === 0xff));
});

test("a used flash is erased, written and read back whole", async () => {
  const { d, p } = await connect();
  d.flash.fill(0x5a);
  await p.lock();
  await p.erase(FLASH, SIZE);
  assert.ok(d.flash.every((b) => b === 0xff));
  await p.write(FLASH, padded(bin));
  const seen = [], back = await p.read(FLASH, SIZE, (f) => seen.push(f));
  assert.equal(compare(back, bin).result, "same");
  assert.equal(await sha256(back.subarray(0, bin.length)), release.bin_sha256);
  assert.equal(seen.at(-1), 1);
  assert.deepEqual(d.flash, wholeFlash(bin, SIZE));
  await p.close();
  assert.equal(d.exclusive, 0); assert.equal(d.opened, false);
});

test("what is in the flash is told apart", async () => {
  const f = wholeFlash(bin, SIZE);
  assert.equal(compare(f, bin).result, "same");
  f[SIZE - 1] = 0; assert.deepEqual(compare(f, bin), { result: "extra", at: FLASH + SIZE - 1 });
  f[100] ^= 1; assert.deepEqual(compare(f, bin), { result: "different", at: FLASH + 100 });
  assert.equal(compare(new Uint8Array(SIZE).fill(0xff), bin).result, "blank");
});

test("writing over data that was not erased is noticed", async () => {
  const { d, p } = await connect();
  d.flash.fill(0x00);
  await p.lock(); await p.write(FLASH, padded(bin));
  assert.equal(compare(await p.read(FLASH, SIZE), bin).result, "different");
});

test("an error of the boot loader is named, and the next command works", async () => {
  const { p } = await connect();
  await assert.rejects(p.read(0x30000000, 256), /invalid address/);
  await assert.rejects(p.command(0x03, new Uint8Array([1, 0, 0, 0x10, 0, 16, 0, 0])), /bad alignment/);
  await assert.rejects(p.command(0x44), /unknown command/);
  assert.equal((await p.read(FLASH, 256)).length, 256);
});

test("short answers are put together, a cable pulled out is an error", async () => {
  const { d, p } = await connect({ piece: 64 });
  d.flash.set(bin);
  assert.deepEqual((await p.read(FLASH, 40000)).subarray(0, 40000), bin.subarray(0, 40000));
  d.gone = true;
  await assert.rejects(p.read(FLASH, 256), /disconnected/);
});

test("chip: an RP2350 in QFN-60 is known, without its unique number", async () => {
  const { p } = await connect();
  assert.deepEqual(await p.chip(), { rp2350: true, romVersion: 4, qfn60: true });
  assert.equal((await (await connect({ qfn80: true })).p.chip()).qfn60, false);
});

test("wrong files are refused", () => {
  assert.throws(() => fromUf2(bin, SIZE), /not a UF2/);
  assert.throws(() => fromUf2(new Uint8Array(0), SIZE), /not a UF2/);
  const other = uf2.slice(); for (let o = 0; o < other.length; o += 512) new DataView(other.buffer).setUint32(o + 28, 0xe48bff56, true);
  assert.throws(() => fromUf2(other, SIZE), /not for an RP2350/);
  const far = uf2.slice(); new DataView(far.buffer).setUint32(512 * 3 + 12, FLASH + SIZE, true);
  assert.throws(() => fromUf2(far, SIZE), /does not go into/);
  assert.throws(() => wholeFlash(new Uint8Array(SIZE + 1), SIZE), /larger/);
});
