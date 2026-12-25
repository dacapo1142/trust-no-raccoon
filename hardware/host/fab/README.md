# 主機 PoC 板的製造檔

`tools/export_fab.py` 在 2026-12-06 從 `host.kicad_pcb`（A11）產生的，不要手改；板子有任何改動就整套重出。
產生之後要跑 `tools/check_fab.py`，它只讀這個資料夾裡的檔案互相核對，並畫出 `placement-check.png`。

| 檔案 | 內容 |
|---|---|
| `host-gerbers.zip` | 上傳給 JLCPCB 的板子檔：`gerbers/` 的全部內容，11 個 Gerber 和 2 個鑽孔檔 |
| `drill-maps/` | 鑽孔圖，給人看的，不上傳 |
| `host-bom.csv` | BOM，59 行、158 顆，每行都有 JLCPCB 編號 |
| `host-cpl.csv` | 貼片座標，158 顆，全部在零件面（Top） |
| `placement.json` | 核對用：每顆零件在板上的焊墊，和 JLCPCB 封裝照座標檔擺上去的焊墊 |
| `pins.md` | 腳位對照：每支腳在板上接的網路，和 JLCPCB 符號給那支腳的名字 |
| `placement-check.png` | `tools/check_fab.py` 畫的：座標檔疊回 Gerber，每顆零件的第 1 腳 |

三份檔案同一個原點：板框外接矩形的西南角（從零件面看的左下角），x 向東、y 向北，板框是 0–70 × 0–66.2 mm。
板子本體是 70 × 65 mm；J6 底下的板子比南緣多伸出一塊 13.2 × 1.2 mm，所以原點在板子本身西南角的正南方 1.2 mm。
鑽孔檔共 334 個座標，全部在板框內。

## 零件

- 料庫資料是 2026-12-05 讀的（`tools/jlc_library.json`）。28 種 basic 料、31 種 extended 料。
- 料庫標成只能用 Standard 貼片的料：沒有。
- 每片的零件費約 12.66 美元（買 1 顆的單價，不含螢幕、手焊件、板子和貼片費）。庫存以 5 片檢查過。
- 不貼的位置（電路圖標 DNP）：R31、R49。
- 自己焊、不在 BOM 和座標檔裡的：
  - J3：除錯排針，要除錯的板子才焊
  - J4：除錯排針，要除錯的板子才焊
  - SW1：在螢幕那一面；只貼零件面。Omron B3FS-1000P（JLCPCB 料庫 C271750），焊墊也收其他引腳跨距 8 到 9 mm 的 6 × 6 mm 貼片輕觸開關。要在貼螢幕之前焊：焊墊離玻璃的位置 1.3 mm、離排線 2.3 mm
  - SW2：同 SW1
- **電感 L1 有方向，而且重要**：有白色圓點的一端要在板上絲印圓點那一端（第 1 腳，接 `+1V1` 和輸出電容）。
  JLCPCB 的封裝把圓點畫在它的第 2 腳那一端（和 Abracon 圖面的頂視圖一樣），所以座標檔裡 L1 比照編號多轉了 180°。
  這是從封裝上畫的圓點判讀的（封裝的 3D 模型白點也在同一側），JLCPCB 實際怎麼放定不了案：在擺放預覽裡看圓點的位置，
  並在訂單備註寫明，例如：
  `L1 (AOTA-B201610S3R3-101-T): the white polarity dot on the part must be at the end next to the silkscreen dot on the PCB (the pad on net +1V1, beside C23). Please do not align it by library pin 1.`

## 座標和旋轉怎麼來的

JLCPCB 貼的是它自己料庫的封裝：把那個封裝轉座標檔的角度，再把封裝的原點放到座標檔的位置。
所以這裡不直接用 KiCad 封裝的原點和角度，而是把每顆料的 JLCPCB 封裝疊到板上的焊墊，
同號的焊墊對同號，疊得上的那個角度和位置才寫進檔案。疊得上的意思是：JLCPCB 封裝的每個焊墊離板上同號的焊墊
最近，而且相距不超過 0.35 mm（兩邊的焊墊長度和外伸量可以不同）；有一顆疊不上就整套不輸出。
`pins.md` 另外列出三個焊墊以上的零件每支腳在板上接的網路和 JLCPCB 符號給的腳名。

角度和 KiCad 不同的零件：

| 零件 | 料號 | KiCad 的角度 | 座標檔的角度 |
|---|---|---|---|
| D1 | BAS16LT1G | 0 | 180 |
| D3 | BZX84C12LT1G | 90 | 270 |
| D4 | BAS16LT1G | 0 | 180 |
| D6 | BAS16LT1G | 0 | 180 |
| J6 | 18061-S10022BC302R | 0 | 180 |
| L1 | AOTA-B201610S3R3-101-T | 0 | 180 |
| Q1 | BSS138LT1G | 0 | 180 |
| Q2 | BSS138LT1G | 0 | 180 |
| Q3 | MMBT3904LT1G | 270 | 90 |
| U1 | TPS2121RUXR | 180 | 90 |
| U3 | TLV76133DCYR | 180 | 90 |
| U4 | LP5907MFX-3.3/NOPB | 0 | 180 |
| U7 | SN74LVC1G66DBVR | 90 | 270 |
| U8 | SN74LVC1G66DBVR | 90 | 270 |
| U9 | SN74LVC1G14DBVR | 0 | 180 |
| U10 | SN74LVC1G14DBVR | 0 | 180 |
| U12 | TPS61040DBVR | 270 | 180 |
| U13 | TSV912IDT | 90 | 0 |
| U14 | TSV912IDT | 0 | 270 |
| U15 | TLV3202AIDR | 0 | 270 |
| U16 | SN74LVC1G66DBVR | 180 | 0 |
| U17 | SN74LVC1G66DBVR | 0 | 180 |
| U18 | SN74LVC1G14DBVR | 0 | 180 |
| U19 | TLP2361(TPL,E | 0 | 180 |

位置和 KiCad 封裝原點不同的零件（JLCPCB 封裝的原點不在同一處），單位 mm，向東、向北為正：

| 零件 | 料號 | 東西 | 南北 |
|---|---|---|---|
| J1 | USB4125-GF-A-0190 | +0.000 | -1.140 |
| J2 | USB4105-GF-A | +0.000 | -1.302 |

## 下單時要選的

依據在 DESIGN.md 第 7 節；JLCPCB 的頁面下單前要再對一次。

- 板子：4 層、70 × 66.2 mm（含 J6 底下伸出的那一塊；本體 70 × 65 mm）、板厚 1.6 mm、疊構 JLC04161H-7628。
  下緣在 J6 底下多伸出的那一塊（13.2 × 1.2 mm）是刻意的，用來托住 J6，要照圖銑出來；它根部的兩個內角畫的是 R0.5，做到 R1.0 以內都可以。訂單備註可以寫：
  `The 13.2 x 1.2 mm tab on the bottom edge, under J6, is intentional: please keep it. Its two inside corners are drawn R0.5; anything up to R1.0 is fine.`
  上傳後看預覽的層序：F、In1（地）、In2（3.3 V）、B。
- 顏色：防焊黑色、絲印白色（使用者 2026-12-06 決定）。螢幕面（Bottom）絲印中間的 logo 是照這個配色畫的：白墨是圖，黑板子是底；防焊換成別的顏色，圖的黑白就不是原來的樣子。
- 通孔：塞孔或蓋油。Gerber 裡通孔都沒有防焊開窗（`check_fab.py` 查過）。
- 表面處理：DESIGN.md 沒有定。板檔的疊構設定寫的是 ENIG；U11 的腳距是 0.4 mm。
- 定位孔：選「客戶已加」，板上有三個 1.152 mm 的孔。
- 訂單編號：選指定位置，零件面絲印有 `JLCJLCJLCJLC`。
- 貼片：Standard PCBA，只貼零件面（Top）；使用者 2026-12-06 決定用 Standard。4 層板的 Economic 只收綠色防焊，黑色要走 Standard（JLCPCB 的貼片能力頁，2026-12-06 讀）。
  同一頁寫 Standard 要工藝邊和光學定位點，單片尺寸從 70 × 70 mm 起。板上有 3 個光學定位點；板子是 70 × 66.2 mm，工藝邊加在哪兩邊、由誰加，下單時要定。
  兩個 USB-C 母座的外殼超出北邊板緣 1.4 mm，J6 超出南邊板緣 1.8 mm：工藝邊加在南北兩邊的話，連接點要避開它們（DESIGN.md 第 7 節），要不要載具也在下單時問。
- J6 是穿孔件，兩端有磁鐵。它底下的板子多伸出一塊托著本體，座面超出那一塊的邊緣 0.6 mm（超出南邊板緣 1.8 mm）。焊的時候本體要平貼在那一塊板子上、座面和那一塊的邊緣平行（焊腳 0.7 mm、孔 1.0 mm，不扶正會歪）。原廠圖面沒有寫能不能過波焊；下單時問 JLCPCB，例如：
  `J6 (C55509467, LXWCONN 18061-S10022BC302R) is a through-hole connector with two magnets. How will it be soldered: wave, selective or by hand? Heat may weaken the magnets, so hand or selective soldering is preferred. Its mating face stands 0.6 mm past the board edge under it; the two USB-C sockets stand 1.4 mm past the opposite edge. Is that acceptable for Standard PCBA, and where can the edge rails go? Please seat J6 flat on the board tab under it, with its mating face parallel to the edge of the tab.`
- 上傳 BOM 和座標檔之後，在 JLCPCB 的擺放預覽逐顆看第 1 腳的圓點。座標檔的角度靠一個沒有證實的假設（LAYOUT.md 第 14 節），
  先看和 JLCPCB 推薦的 KiCad 外掛角度不同的 6 顆：U11、U3、U12、U1、U19、L1，再看兩個 USB-C 母座的位置和 J6 的方向（本體要朝板外、蓋在下緣伸出的那一塊上；它在座標檔裡轉了 180°，因為 JLCPCB 封裝的腳號和板上的相反），然後是其餘的。

## 檔案清單

- `gerbers/host-B_Cu.gbl`
- `gerbers/host-B_Mask.gbs`
- `gerbers/host-B_Paste.gbp`
- `gerbers/host-B_Silkscreen.gbo`
- `gerbers/host-Edge_Cuts.gm1`
- `gerbers/host-F_Cu.gtl`
- `gerbers/host-F_Mask.gts`
- `gerbers/host-F_Paste.gtp`
- `gerbers/host-F_Silkscreen.gto`
- `gerbers/host-In1_Cu.g1`
- `gerbers/host-In2_Cu.g2`
- `gerbers/host-NPTH.drl`
- `gerbers/host-PTH.drl`
