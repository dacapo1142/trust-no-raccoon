import { FLASH, PAGE, Picoboot, USB_FILTER, compare, fromUf2, sha256, wholeFlash } from "./picoboot.js";

const FLASH_SIZE = 2 * 1024 * 1024;                       // the RP2354A's own flash
const TEXT = {
  "zh-Hant": {
    other: "English", tagline: "離線的 BIP39 助憶詞產生器：燒錄和驗證韌體",
    raccoon: "不要相信這隻浣熊。", raccoon_text: "燒錄這裡釋出的檔案，就是在相信它；這一頁只是方便試用。更好的做法是自己審查原始碼、自己編譯，再燒自己的檔案（第 4 段），或乾脆自己做一個。", readme: "怎麼做",
    warning: "這是概念驗證的硬體，沒有經過第三方審計；熵評估是專案自己做的，只測過一塊板。不要拿它產生的助憶詞保管真的資產。",
    s1: "1. 接上板子", s1_text: "拔掉 PWR 孔，用傳輸線把 FW 孔接到電腦。FW 孔一供電，晶片就停在燒錄模式，裡面的韌體不會執行。",
    unsupported: "這個瀏覽器不支援 WebUSB。請用電腦版的 Chrome 或 Edge，或照第 4 段用 UF2 檔案燒錄。",
    connect: "連接板子", s2: "2. 燒錄或檢查", s2_text: "燒錄會清空整顆 flash、寫入韌體，再整顆讀回來比對。只檢查的話不會寫入任何東西。",
    flash: "燒錄", check: "只檢查", read_back: "從板子讀回來的 SHA-256", expected: "應該是",
    s3: "3. 開始用", s3_text: "拔掉 FW 孔，改接 PWR 孔，螢幕會先顯示警告，按 A 繼續。產生助憶詞的時候，PWR 孔接充電器或行動電源，不要接電腦。",
    files: "4. 檔案", uf2_text: "不用網頁也能燒錄：板子接上後會出現一個叫 RP2350 的磁碟，把 UF2 檔案拖進去就好。",
    releases: "GitHub 用同一份原始碼編譯的檔案", own: "燒錄自己編譯的韌體", own_text: "選一個 .uf2 或 .bin 檔。檔案只在這個瀏覽器裡讀取，不會上傳。",
    trust: "不相信這個網頁？", trust_text: "應該的。網頁說的「相同」只有在網頁本身沒被動過手腳時才算數。自己從原始碼編譯，再用 picotool 把 flash 讀回來比對：",
    source: "原始碼、電路和外殼在 GitHub", release: (r) => `版本 ${r.version}（${r.date}），${r.bin_bytes.toLocaleString()} 位元組`,
    connected: (c) => `已連接 RP2354A，開機 ROM 版本 ${c.romVersion}`, not_ours: "這不是 RP2354A，不是這個專案的板子，所以不會寫入。",
    gone: "板子已經拔掉。", locking: "準備中…", erasing: "清空 flash…", writing: "寫入韌體…", reading: "整顆讀回來…",
    keep: "過程中不要拔線。", own_file: (n) => `改用 ${n}`, bad_file: (e) => `這個檔案不能用：${e}`,
    same: "完全相同", same_text: "flash 裡只有這一版韌體，其他地方都是空白。", extra: "韌體相同，但後面還有別的資料",
    extra_text: (a) => `從位址 ${a} 起不是空白，通常是上一版比較大的韌體留下來的。按「燒錄」會整顆清乾淨。`,
    different: "不相同", different_text: (a) => `從位址 ${a} 起和這一版不一樣：是別的版本，或被改過。`,
    blank: "flash 是空白的", blank_text: "這塊板子還沒有燒錄過。", failed_write: "寫入後比對不符", failed_write_text: "先不要使用這塊板子，換一條線或孔再燒錄一次。",
    error: "沒有完成", error_text: (e) => `${e}。拔掉再接上，重新連接後再試一次。`,
  },
  en: {
    other: "中文", tagline: "Offline BIP39 seed generator: flash and verify its firmware",
    raccoon: "Trust no raccoon.", raccoon_text: "Flashing the file released here means trusting it; this page is only for trying things out. Better: audit the source, build it and flash your own file (part 4), or build your own device.", readme: "How",
    warning: "This is proof-of-concept hardware. It has had no third-party audit; its entropy was assessed only by the project itself, on one board. Do not keep real funds on seed words it makes.",
    s1: "1. Plug in the board", s1_text: "Unplug the PWR port and connect the FW port to your computer with a data cable. While FW has power the chip stays in its boot loader and the firmware in it does not run.",
    unsupported: "This browser has no WebUSB. Use Chrome or Edge on a computer, or the UF2 file in part 4.",
    connect: "Connect the board", s2: "2. Flash or check", s2_text: "Flashing erases the whole flash, writes the firmware and reads the whole flash back to compare it. Checking writes nothing.",
    flash: "Flash", check: "Only check", read_back: "SHA-256 read back from the board", expected: "should be",
    s3: "3. Use it", s3_text: "Unplug FW and connect PWR; the display shows a warning first, button A goes on. When you make seed words, power PWR from a charger or power bank, not from a computer.",
    files: "4. Files", uf2_text: "You can flash without this page: the board appears as a drive called RP2350. Drop the UF2 file onto it.",
    releases: "The files GitHub built from the same source", own: "Flash firmware you built yourself", own_text: "Choose a .uf2 or .bin file. It is read in this browser only and not uploaded.",
    trust: "Don't trust this page?", trust_text: "Good. “Identical” only means something if the page itself is honest. Build the firmware from source and compare the flash yourself with picotool:",
    source: "Source code, circuit and enclosure on GitHub", release: (r) => `Version ${r.version} (${r.date}), ${r.bin_bytes.toLocaleString("en")} bytes`,
    connected: (c) => `Connected: RP2354A, boot ROM version ${c.romVersion}`, not_ours: "This is not an RP2354A, so not a board of this project. Nothing will be written.",
    gone: "The board was unplugged.", locking: "Getting ready…", erasing: "Erasing the flash…", writing: "Writing the firmware…", reading: "Reading all of it back…",
    keep: "Do not unplug it now.", own_file: (n) => `Using ${n} instead`, bad_file: (e) => `This file cannot be used: ${e}`,
    same: "Identical", same_text: "The flash holds this version and nothing else; the rest is blank.", extra: "The firmware is identical, but there is more behind it",
    extra_text: (a) => `The flash is not blank from ${a} on, usually left over from a larger older version. “Flash” clears all of it.`,
    different: "Not identical", different_text: (a) => `It differs from this version from ${a} on: another version, or it was changed.`,
    blank: "The flash is blank", blank_text: "This board has not been flashed yet.", failed_write: "Written, but it does not match", failed_write_text: "Do not use this board yet. Try another cable or port and flash it again.",
    error: "Not finished", error_text: (e) => `${e}. Unplug the board, plug it in again, connect and retry.`,
  },
};

const $ = (id) => document.getElementById(id);
let language = navigator.language.startsWith("zh") ? "zh-Hant" : "en";
let release = null, image = null, own = null, board = null, chip = null, busy = false, shown = null, step = null;
const t = () => TEXT[language];
const at = (a) => "0x" + a.toString(16);

// Everything on the page is drawn from the state above, so that the language can change at any time.
function draw() {
  document.documentElement.lang = language;
  for (const e of document.querySelectorAll("[data-t]")) e.textContent = t()[e.dataset.t];
  $("language").textContent = t().other;
  $("readme").href = "https://github.com/dacapo1142/trust-no-raccoon" + (language === "en" ? "#readme" : "/blob/main/README.zh-Hant.md");
  if (release) {
    $("release").textContent = t().release(release);
    for (const k of ["bin", "uf2"]) { $(k).textContent = release[k]; $(k).href = "firmware/" + release[k]; $(k + "_hash").textContent = release[k + "_sha256"]; }
    $("size").textContent = release.bin_bytes;
  }
  $("connect").disabled = busy || !navigator.usb;
  $("unsupported").hidden = Boolean(navigator.usb);
  $("flash").disabled = $("check").disabled = busy || !board || !image || !chip?.ours;
  $("file").disabled = busy;
  $("device").textContent = chip === "gone" ? t().gone : chip ? (chip.ours ? t().connected(chip) : t().not_ours) : "";
  $("chosen").textContent = own ? (own.error ? t().bad_file(own.error) : t().own_file(own.name)) : "";
  $("work").hidden = !busy;
  if (step) $("step").textContent = `${t()[step]} ${step === "erasing" || step === "writing" ? t().keep : ""}`;
  $("result").hidden = !shown;
  if (shown) {
    $("result").className = shown.kind === "same" ? "good" : ["extra", "blank"].includes(shown.kind) ? "" : "bad";
    $("verdict").textContent = t()[shown.kind];
    const text = t()[shown.kind + "_text"];
    $("detail").textContent = typeof text === "function" ? text(shown.what) : text;
    $("found").textContent = shown.found ?? ""; $("wanted").textContent = shown.wanted ?? "";
    for (const id of ["found", "wanted"]) $(id).parentElement.hidden = !shown.found;
  }
}

const progress = (name) => { step = name; $("bar").value = 0; draw(); return (f) => { $("bar").value = f; }; };

async function connect() {
  let device;
  try { device = await navigator.usb.requestDevice({ filters: [USB_FILTER] }); } catch { return; }        // nothing chosen
  shown = null; busy = true; progress("locking");
  try {
    if (board) await board.close();
    board = new Picoboot(device);
    await board.open();
    chip = await board.chip();
    chip.ours = chip.rp2350 && chip.qfn60;
  } catch (e) { board = null; chip = null; shown = { kind: "error", what: e.message.replace(/\.$/, "") }; }
  busy = false; step = null; draw();
}

async function run(write) {
  busy = true; shown = null;
  const wantedImage = image;
  try {
    progress("locking");
    await board.lock();
    if (write) {
      const pages = wholeFlash(wantedImage, Math.ceil(wantedImage.length / PAGE) * PAGE);
      await board.erase(FLASH, FLASH_SIZE, progress("erasing"));
      await board.write(FLASH, pages, progress("writing"));
    }
    const flash = await board.read(FLASH, FLASH_SIZE, progress("reading"));
    const { result, at: where } = compare(flash, wantedImage);
    shown = { kind: write && result !== "same" ? "failed_write" : result, what: where === undefined ? "" : at(where),
      found: await sha256(flash.subarray(0, wantedImage.length)), wanted: await sha256(wantedImage) };
  } catch (e) { shown = { kind: "error", what: e.message.replace(/\.$/, "") }; }
  busy = false; step = null; draw();
}

async function choose(file) {
  shown = null; own = null; image = release ? release.image : null;
  if (file) {
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      const read = file.name.toLowerCase().endsWith(".uf2") ? fromUf2(bytes, FLASH_SIZE) : bytes;
      if (!read.length) throw new Error("empty");
      wholeFlash(read, FLASH_SIZE);
      image = read; own = { name: file.name };
    } catch (e) { own = { name: file.name, error: e.message }; image = null; }
  }
  draw();
}

async function load() {
  const r = await (await fetch("firmware/release.json", { cache: "no-cache" })).json();
  r.image = new Uint8Array(await (await fetch("firmware/" + r.bin)).arrayBuffer());
  if (r.image.length !== r.bin_bytes || await sha256(r.image) !== r.bin_sha256) throw new Error("the firmware file does not match release.json");
  release = r; image ??= r.image;
}

$("language").addEventListener("click", () => { language = language === "en" ? "zh-Hant" : "en"; draw(); });
$("connect").addEventListener("click", connect);
$("flash").addEventListener("click", () => run(true));
$("check").addEventListener("click", () => run(false));
$("file").addEventListener("change", (e) => choose(e.target.files[0]));
navigator.usb?.addEventListener("disconnect", (e) => { if (board && e.device === board.device) { board = null; chip = "gone"; draw(); } });
window.addEventListener("beforeunload", (e) => { if (busy) e.preventDefault(); });
draw();
load().catch((e) => { shown = { kind: "error", what: e.message.replace(/\.$/, "") }; }).finally(draw);
