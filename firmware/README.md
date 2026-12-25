# 韌體

| 資料夾 | 內容 |
|---|---|
| `app/` | **正式韌體 `seed_trng`**：四個內建來源各自做健康測試、各自雜湊，XOR 成 256 bit，螢幕顯示 24 個字。沒有 USB、序列埠和寫 flash 的程式 |
| `bringup/` | PoC 板的測試程式，只載進 RAM，不寫 flash。螢幕 5 V 只有第三階段會開。`main.c` 是第一階段，高壓不開；`stage2.c` 是第二階段，**會短暫打開約 16 V 的高壓**；`stage3.c` 是第三階段，測螢幕：按鍵 A 打開並換下一張圖，B 關掉，十分鐘自動關。測試圖由 `make_images.py` 產生 |
| `entropy/` | **熵評估**：錄原始資料、照 NIST SP 800-90B 估計、各來源的物理依據。結果和限制見[報告](entropy/README.md) |
| `third_party/` | 不在 repo 裡，要自己放：Raspberry Pi pico-sdk 2.3.1 和它指定版本的 TinyUSB（`86ad6e56`），見下面 |

## 正式韌體（`app/`）

先抓 pico-sdk（已經有的話，cmake 加 `-DPICO_SDK_PATH=路徑`）：

```bash
git clone --branch 2.3.1 --depth 1 https://github.com/raspberrypi/pico-sdk firmware/third_party/pico-sdk-2.3.1 && git -C firmware/third_party/pico-sdk-2.3.1 submodule update --init --depth 1 lib/tinyusb
```

FW 孔接電腦，編譯、寫入並比對。只想試用釋出的檔案，可以用[網頁燒錄](https://dacapo1142.github.io/trust-no-raccoon/)：

```bash
cd firmware/app && cmake -G Ninja -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build --target seed_trng
```

```bash
picotool load -v firmware/app/build/seed_trng.elf
```

拔掉 FW 孔、改接 PWR 孔才會執行。同一份原始碼不管在哪一天、哪個資料夾編，`seed_trng.bin` 都完全相同（同一個編譯器版本），所以可以讀回來比雜湊。

| 畫面 | A | B 按住兩秒 |
|---|---|---|
| 警告（只有釋出的韌體，每次開機） | 到開始 | 到開始 |
| 開始 | 收集亂數，約 1 分鐘，然後顯示 24 個字 | 關螢幕，再按 A 打開 |
| 助憶詞 → QR code → 驗算 → 量測值 | 下一頁，循環 | 清除，回到開始 |
| 有來源不合格 | 再試一次 | 回到開始 |

**拔線之前先按住 B 清除。** 直接拔線的話，螢幕和 RAM 會不會留下痕跡還沒有測過。

**QR code。** 標準的 [SeedQR](https://github.com/SeedSigner/seedsigner/blob/dev/docs/seed_qr/README.md)：每個字在字表裡的編號（從 0 算起）寫成四位數，共 96 個數字。只給離線的簽名裝置掃，掃完核對它顯示的 24 個字。

**警告。** 釋出的韌體每次開機都會先提醒不要相信它。讀過原始碼、自己編譯的人可以關掉；開關寫在原始碼裡，這裡不說在哪。關掉以後編出來的檔案就和釋出的不同，所以要比對雜湊時，用沒改過的原始碼編。

**驗算。** `K = SHA-256("seed-trng/A" 接原始資料)`，B、C、M（晶片內建）同樣；四個 K 相 XOR 就是「=」那一列，照 BIP39 轉成 24 個字。

| 檔案 | 內容 |
|---|---|
| `core.c` | 雜湊、BIP39、健康測試；不碰硬體 |
| `qr.c` | 把 24 個字編成 QR code；不碰硬體 |
| `ui.c` | 每一頁怎麼畫；不碰硬體 |
| `app.c` | 收集、螢幕、高壓、按鍵 |
| `english.txt` | BIP39 英文字表，SHA-256 和公開值相同；開機時韌體會再算一次 |
| `test_core.py` | 在電腦上測 `core.c`：和 hashlib 比對，餵板子錄下的資料和各種壞掉的來源 |
| `test_qr.py` | 把 QR 那一頁交給 ZBar 解回來：規格的範例、308 組助憶詞、100 張弄髒的圖 |
| `test_ui.py` | 把每一頁畫成 `pages.png` |
| `load_test.py`、`test_board.py`、`test_faults.py` | 在板子上測：測試版 `seed_trng_test` 只載進 RAM、帶 USB，把原始資料傳回電腦重算。**測試版產生的字到過電腦，不能用** |

中文是用 Noto Sans CJK TC（SIL 開放字型授權）畫成點陣放進去的，0.3 版起。0.4 版加上警告和 QR code。0.5 版把 QR 頁的說明寫清楚。

**發佈。** `.github/workflows/firmware.yml` 每次推送都在 GitHub 的機器上編譯，並和 `docs/firmware/` 的檔案比對，不同就失敗。推送 `v0.4` 這樣的標籤時，才把 GitHub 編的檔案放到發佈頁，附上 SHA-256 和來源證明。發佈新版的順序：改 `CMakeLists.txt` 的版本號、編譯、把檔案和 `release.json` 放進 `docs/firmware/`、推送並等 GitHub 編過，最後才推標籤。

## 測試程式（`bringup/`）

另外要有 `picotool`（Homebrew）、`arm-none-eabi-gcc`、cmake、ninja。板子用 FW 孔接電腦。

編譯：

```bash
cd firmware/bringup && cmake -G Ninja -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build
```

載進 RAM 執行：

```bash
picotool load -x firmware/bringup/build/bringup.elf
```

讀電壓和腳位（`i`）、TRNG C（`c`）、TRNG B（`b`）、B 開著時的 TRNG C（`d`）；`k` 聽按鍵 20 秒，`u` 回到燒錄模式：

```bash
python3 firmware/bringup/talk.py i c b d
```

聽按鍵，最多 180 秒，兩顆各按三下就停：

```bash
python3 firmware/bringup/listen.py 180
```

分析資料：

```bash
python3 firmware/bringup/analyse.py firmware/bringup/data/*.txt
```

## 寫進 flash，從 PWR 孔開機

`stage3_flash` 是第三階段的螢幕測試，從 flash 執行。寫入並比對：

```bash
picotool load -v firmware/bringup/build/stage3_flash.elf
```

FW 孔插著時它不會執行，這是設計。拔掉 FW 孔、改接 PWR 孔，按 A 顯示第一張圖。

## 第二階段：高壓和 TRNG A

跑的時候不要碰板子，也不要讓金屬碰到。超過 18 V 會自動關，每個指令結束時高壓都是關的。板子還在跑別的測試程式時，先用 `talk.py u` 回到燒錄模式（最後會出現一個 `Device not configured` 的錯誤，那是板子重置，正常）。

```bash
picotool load -x firmware/bringup/build/stage2.elf
```

`t` 用 9 V 的門檻試自動關斷，`h` 開高壓 1 秒並量電壓，`A`、`O` 是高壓開、關時的 TRNG A，`e`、`g` 是高壓開、關時的 TRNG C，`f` 是高壓開著時的 TRNG B：

```bash
python3 firmware/bringup/talk.py t h A O
```

```bash
python3 firmware/bringup/analyse_a.py firmware/bringup/data/*-A.txt firmware/bringup/data/*-O.txt
```
