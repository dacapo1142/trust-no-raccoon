<img src="docs/logo.svg" alt="" width="110" align="right">

# entropanda

[English](README.md)

離線產生 BIP39 助憶詞的裝置，亂數來自好幾個互相獨立的雜訊源。名字是 entropy（熵）加 trash panda（浣熊的俗稱）。

**用瀏覽器燒錄：<https://dacapo1142.github.io/entropanda/>**

> **概念驗證。** 做出一塊板子，可以正常運作。[熵評估](firmware/entropy/README.md)是專案自己照 NIST SP 800-90B 做的，只測了這一塊板。沒有經過第三方審計，外殼還沒有印過。不要拿它產生的助憶詞保管真的資產。

![板子的螢幕面](hardware/host/render-bottom.png)

## 怎麼運作

- **四個來源，用 XOR 混在一起。** 突崩雜訊、熱雜訊、振盪器的抖動，加上 RP2354A 內建的亂數產生器。每一個都各自做健康測試、各自雜湊，結果至少和其中最好的一個一樣好。有任何一個不合格就不顯示助憶詞。
- **沒有外洩的路。** 沒有無線、沒有電池；正式韌體沒有 USB 和序列埠的程式，也不寫 flash。助憶詞只在 RAM 和螢幕上，按住 B 或斷電就清除。
- **可以自己驗證。** 驗算頁列出四個值和它們的 XOR，可以手動重算。韌體的編譯結果可以重現，晶片開放讀回，也沒有要你信任的 secure boot。
- **兩個 USB-C 孔。** PWR 只供電，資料線沒有接。FW 用來燒錄：它一供電，晶片就停在 ROM 的燒錄模式，韌體不會執行。

## 燒錄和驗證

用電腦版的 Chrome 或 Edge 打開[網頁燒錄](https://dacapo1142.github.io/entropanda/)。它會清空整顆 flash、寫入韌體，再整顆讀回來比對。也可以把 UF2 檔案拖進 `RP2350` 磁碟，或自己編譯：[firmware/README.md](firmware/README.md)。

網頁可以謊報自己的結果。在意的話，從原始碼編譯，再用 `picotool save` 讀回來比對，做法寫在網頁上。

## 資料夾

| 資料夾 | 內容 |
|---|---|
| `docs/` | 網頁燒錄（GitHub Pages）和釋出的韌體 |
| `firmware/app/` | 韌體，以及在電腦上和板子上的測試 |
| `firmware/bringup/` | 新板子的測試程式 |
| `hardware/host/` | 電路圖、板子和製造檔（KiCad 10），由 `tools/` 裡的程式產生 |
| `hardware/enclosure/` | 3D 列印的外殼（OpenSCAD），要印的檔案在 `print/` |
| `DESIGN.md` | 設計紀錄：決定、出處、審查、量測 |
| `tests/` | 網頁燒錄的測試：`node --test tests/*.test.mjs` |

TRNG A 的電路有大約 16 V 的電壓，動手之前先讀 `DESIGN.md`。

## 授權

[MIT](LICENSE)，硬體也是。第三方的部分：[THIRD_PARTY.md](THIRD_PARTY.md)。
