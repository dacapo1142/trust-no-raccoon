<img src="docs/logo.svg" alt="" width="110" align="right">

# trust-no-raccoon

[English](README.md)

**不要相信這個 repo。自己審查它；更好的是，自己做一個。**

離線產生 BIP39 助憶詞的裝置，亂數來自四個雜訊源。這裡有電路、板子、韌體和外殼。

> **概念驗證。** 做出一塊板子，可以正常運作。[熵評估](firmware/entropy/README.md)是專案自己做的，只測了這一塊板；沒有經過第三方審計，外殼還沒有印過。不要拿它產生的助憶詞保管真的資產。

## 為什麼浣熊看起來很邪惡

2026 年 10 月，東南亞一家授權經銷商賣出的一些 Ledger 硬體錢包，被發現[裡面藏了一片額外的電路板](https://www.helpnetsecurity.com/2026/10/12/ledger-wallets-compromised-via-hardware-implant/)。拆開自己那一台的買家說，它裝在螢幕下面，讀走畫面上的助憶詞，再用自己的 LTE 晶片和 eSIM 傳出去；機器送到時封膜完整，也通過了官方的正品驗證。Ledger 表示自己的系統和直營通路沒有被入侵。鏈上研究者估計損失超過 9,300 萬美元，Ledger 沒有證實這個數字。

大家相信的是一個名字。所以這個專案的名字和長相，都在叫你不要相信它。

**要證明的概念**是：你完全可以從無到有，讓 AI 替你做出可用的硬體和韌體。這台裝置只是一個例子。目標不是讓你用它，而是讓你做出自己的。

## 怎麼用這個 repo

從最好到最差：

1. **只拿走概念**，其餘自己建構。
2. **改它。** 開發自己的韌體，修改電路，換成自己選的零件。
3. **照用，但全部檢查。** 用你自己選的 AI 審查每一個檔案，自己編譯韌體，自己下單電路板。如果板子是別人替你做的，上面那種後門放進這台裝置一樣有效。
4. **直接燒錄釋出的檔案**，用[網頁](https://dacapo1142.github.io/trust-no-raccoon/)或到[發佈頁](https://github.com/dacapo1142/trust-no-raccoon/releases)下載。適合試玩板子，但這就是在相信浣熊，所以這份韌體每次開機都會先跳出警告。警告可以關掉，開關只寫在原始碼裡：讀過程式的人自然會找到。

這個 repo 對自己的描述也都只是聲稱，包括「審查過」、「測試過」和熵的數字。審查沒有找到問題，也不是證明；可以的話，用和寫程式的不同的 AI 來審，因為同一個 AI 可能漏掉同樣的錯。

可以從這些地方查起：

| 問題 | 看哪裡 |
|---|---|
| 助憶詞是不是只從雜訊來？ | `firmware/app/app.c`、`firmware/app/core.c` |
| 釋出的檔案真的是這份原始碼編的嗎？ | 自己編譯，和 `docs/firmware/` 以及 GitHub 用 `.github/workflows/firmware.yml` 編的檔案比對 |
| 製造檔和電路圖一致嗎？ | `hardware/host/` |
| 板子上有沒有電路圖裡沒有的零件？ | 你手上的板子 |
| 燒錄網頁誠實嗎？ | `docs/app.js`、`docs/picoboot.js` |
| 熵的數字站得住腳嗎？ | `firmware/entropy/`，用你自己錄的資料 |

![板子的螢幕面](hardware/host/render-bottom.png)

## 怎麼運作

- **四個來源，用 XOR 混在一起。** 突崩雜訊、熱雜訊、振盪器的抖動，加上 RP2354A 內建的亂數產生器。每一個都各自做健康測試、各自雜湊，結果至少和其中最好的一個一樣好。有任何一個不合格就不顯示助憶詞。
- **沒有外洩的路。** 沒有無線、沒有電池；正式韌體沒有 USB 和序列埠的程式，也不寫 flash。助憶詞只在 RAM 和螢幕上，按住 B 或斷電就清除。
- **24 個字，還有 QR code。** 助憶詞的下一頁是 [SeedQR](https://github.com/SeedSigner/seedsigner/blob/dev/docs/seed_qr/README.md)，給有鏡頭的離線簽名裝置掃描。裡面是每個字在 BIP39 字表裡的編號，一個字四位數，所以手機掃到的是一串數字。那串數字就等於助憶詞，不要用手機掃。
- **可以自己驗證。** 驗算頁列出四個值和它們的 XOR，可以手動重算。韌體的編譯結果可以重現，晶片開放讀回，也沒有要你信任的 secure boot。
- **兩個 USB-C 孔。** PWR 只供電，資料線沒有接。FW 用來燒錄：它一供電，晶片就停在 ROM 的燒錄模式，韌體不會執行。

## 燒錄和驗證

自己編譯：[firmware/README.md](firmware/README.md)。編譯器版本相同的話，編出來的檔案一個位元都不差。每次改動 GitHub 也會自己編一次：[發佈頁](https://github.com/dacapo1142/trust-no-raccoon/releases)的檔案就是在那裡編的，和 `docs/firmware/` 的不同就不會發佈。

想先試釋出的檔案，用電腦版的 Chrome 或 Edge 打開[網頁燒錄](https://dacapo1142.github.io/trust-no-raccoon/)，或把 UF2 檔案拖進 `RP2350` 磁碟；網頁也可以燒你自己編譯的檔案。它會清空整顆 flash、寫入韌體，再整顆讀回來比對，但網頁可以謊報自己的結果，要用 `picotool save` 自己核對，做法寫在網頁上。

## 資料夾

| 資料夾 | 內容 |
|---|---|
| `docs/` | 網頁燒錄（GitHub Pages）和釋出的韌體 |
| `firmware/app/` | 韌體，以及在電腦上和板子上的測試 |
| `firmware/entropy/` | 錄下四個來源的原始資料並評估熵 |
| `firmware/bringup/` | 新板子的測試程式 |
| `hardware/host/` | 電路圖、板子和製造檔（KiCad 10），由 `tools/` 裡的程式產生 |
| `hardware/enclosure/` | 3D 列印的外殼（OpenSCAD），要印的檔案在 `print/` |
| `DESIGN.md` | 設計紀錄：決定、出處、審查、量測 |
| `tests/` | 網頁燒錄的測試：`node --test tests/*.test.mjs` |

TRNG A 的電路有大約 16 V 的電壓，動手之前先讀 `DESIGN.md`。

## 授權

[MIT](LICENSE)，硬體也是。第三方的部分：[THIRD_PARTY.md](THIRD_PARTY.md)。
