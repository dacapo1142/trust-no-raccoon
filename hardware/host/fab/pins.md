# 腳位對照：板上的網路和 JLCPCB 符號的腳名

`tools/export_fab.py` 產生的。三個焊墊以上的零件每顆一張表：焊墊編號、板上接的網路、JLCPCB 料庫裡這顆料的符號給那支腳的名字。
兩邊的庫是不同的人畫的，名字和網路對得起來，表示腳位編號沒有錯位。名字是 GND 類而網路不是地、或名字是電源類而網路是地，程式會直接停下來。

### D1，BAS16LT1G（C94377）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | GND | A |
| 2 | （不接） | 2 |
| 3 | Q2_G | C |

### D3，BZX84C12LT1G（C82475）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | GND | A |
| 2 | （不接） | 2 |
| 3 | NOISE_Z | C |

### D4，BAS16LT1G（C94377）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | OPTO_K | A |
| 2 | （不接） | 2 |
| 3 | OPTO_A | C |

### D6，BAS16LT1G（C94377）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | FW_SENSE | A |
| 2 | （不接） | 2 |
| 3 | +3V3 | C |

### J1，USB4125-GF-A-0190（C5246813）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| A12 | GND | GND |
| A5 | CC1_PWR | CC1 |
| A9 | VBUS_PWR | VBUS |
| B12 | GND | GND |
| B5 | CC2_PWR | CC2 |
| B9 | VBUS_PWR | VBUS |
| SH | GND | （沒有這個編號） |

### J2，USB4105-GF-A（C3020560）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| A1 | GND | GND |
| A12 | GND | GND |
| A4 | VBUS_FW | VBUS |
| A5 | CC1_FW | CC1 |
| A6 | USB_FW_DP | DP1 |
| A7 | USB_FW_DM | DN1 |
| A8 | （不接） | SBU1 |
| A9 | VBUS_FW | VBUS |
| B1 | GND | GND |
| B12 | GND | GND |
| B4 | VBUS_FW | VBUS |
| B5 | CC2_FW | CC2 |
| B6 | USB_FW_DP | DP2 |
| B7 | USB_FW_DM | DN2 |
| B8 | （不接） | SBU2 |
| B9 | VBUS_FW | VBUS |
| SH | GND | （沒有這個編號） |

### J5，FH34SRJ-10S-0.5SH(50)（C324723）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | GND | 1 |
| 2 | GND | 2 |
| 3 | +5V_LCD | 3 |
| 4 | +5V_LCD | 4 |
| 5 | +5V_LCD | 5 |
| 6 | LCD_DISP | 6 |
| 7 | LCD_EXTCOMIN | 7 |
| 8 | LCD_SCS | 8 |
| 9 | LCD_SI | 9 |
| 10 | LCD_SCLK | 10 |
| MP | （不接） | （沒有這個編號） |

### Q1，BSS138LT1G（C82045）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | Q1_G | G |
| 2 | GND | S |
| 3 | Q1_D | D |

### Q2，BSS138LT1G（C82045）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | Q2_G | G |
| 2 | GND | S |
| 3 | RUN | D |

### Q3，MMBT3904LT1G（C81464）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | GND | 1 |
| 2 | NOISE_Q | 2 |
| 3 | （不接） | 3 |

### U1，TPS2121RUXR（C485916）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | VSYS | OUT |
| 2 | VBUS_FW | IN2 |
| 3 | GND | CP2 |
| 4 | OV_FW | OV2 |
| 5 | OV_PWR | OV1 |
| 6 | GND | PR1 |
| 7 | VBUS_PWR | IN1 |
| 8 | VSYS | OUT |
| 9 | GND | ST |
| 10 | MUX_ILM | ILM |
| 11 | MUX_SS | SS |
| 12 | GND | GND |

### U3，TLV76133DCYR（C7527500）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | GND | GND |
| 2 | +3V3 | OUT |
| 3 | VSYS | IN |

### U4，LP5907MFX-3.3/NOPB（C80670）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | VSYS | IN |
| 2 | GND | GND |
| 3 | +3V3 | EN |
| 4 | （不接） | N/C |
| 5 | +3V3A | OUT |

### U5，TPS60150DRVR（C182429）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | GND | GND |
| 2 | +3V3 | VIN |
| 3 | +5V_LCD | VOUT |
| 4 | CP_P | CP+ |
| 5 | CP_N | CP- |
| 6 | LCD_5V_EN | ENA |
| 7 | GND | EP |

### U6，TPD2E2U06DRLR（C1972959）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | （不接） | NC |
| 2 | （不接） | NC |
| 3 | USB_FW_DP | IO1 |
| 4 | GND | GND |
| 5 | USB_FW_DM | IO2 |

### U7，SN74LVC1G66DBVR（C133643）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | USB_FW_DP | A |
| 2 | USB_SW_DP | B |
| 3 | GND | GND |
| 4 | FW_PRESENT | C |
| 5 | +3V3 | VCC |

### U8，SN74LVC1G66DBVR（C133643）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | USB_FW_DM | A |
| 2 | USB_SW_DM | B |
| 3 | GND | GND |
| 4 | FW_PRESENT | C |
| 5 | +3V3 | VCC |

### U9，SN74LVC1G14DBVR（C7835）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | （不接） | N.C |
| 2 | FW_SENSE | A |
| 3 | GND | GND |
| 4 | FW_PRESENT_N | Y |
| 5 | +3V3 | VCC |

### U10，SN74LVC1G14DBVR（C7835）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | （不接） | N.C |
| 2 | FW_PRESENT_N | A |
| 3 | GND | GND |
| 4 | FW_PRESENT | Y |
| 5 | +3V3 | VCC |

### U11，RP2354A（C41378174）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | +3V3 | IOVDD |
| 2 | UART_TX | GPIO0 |
| 3 | UART_RX | GPIO1 |
| 4 | （不接） | GPIO2 |
| 5 | （不接） | GPIO3 |
| 6 | +1V1 | DVDD |
| 7 | （不接） | GPIO4 |
| 8 | （不接） | GPIO5 |
| 9 | TRNGB_SW1EN | GPIO6 |
| 10 | TRNGB_SW2EN | GPIO7 |
| 11 | +3V3 | IOVDD |
| 12 | TRNGB_COMP1 | GPIO8 |
| 13 | TRNGB_COMP2 | GPIO9 |
| 14 | TRNGC_OSC | GPIO10 |
| 15 | （不接） | GPIO11 |
| 16 | POGO_RX | GPIO12 |
| 17 | HV_EN | GPIO13 |
| 18 | BTN_A | GPIO14 |
| 19 | BTN_B | GPIO15 |
| 20 | +3V3 | IOVDD |
| 21 | XIN | XIN |
| 22 | XOUT | XOUT |
| 23 | +1V1 | DVDD |
| 24 | SWCLK | SWCLK |
| 25 | SWDIO | SWDIO |
| 26 | RUN | RUN |
| 27 | LCD_5V_EN | GPIO16 |
| 28 | LCD_SCS | GPIO17 |
| 29 | LCD_SCLK | GPIO18 |
| 30 | +3V3 | IOVDD |
| 31 | LCD_SI | GPIO19 |
| 32 | LCD_EXTCOMIN | GPIO20 |
| 33 | LCD_DISP | GPIO21 |
| 34 | （不接） | GPIO22 |
| 35 | （不接） | GPIO23 |
| 36 | （不接） | GPIO24 |
| 37 | （不接） | GPIO25 |
| 38 | +3V3 | IOVDD |
| 39 | +1V1 | DVDD |
| 40 | TRNGA_ADC_X121 | GPIO26_ADC0 |
| 41 | VHV_MON | GPIO27_ADC1 |
| 42 | VSYS_MON | GPIO28_ADC2 |
| 43 | TRNGA_ADC_X11 | GPIO29_ADC3 |
| 44 | +3V3 | ADC_AVDD |
| 45 | +3V3 | IOVDD |
| 46 | VREG_AVDD | VREG_AVDD |
| 47 | GND | VREG_PGND |
| 48 | VREG_LX | VREG_LX |
| 49 | +3V3 | VREG_VIN |
| 50 | +1V1 | VREG_FB |
| 51 | USB_DM | USB_DM |
| 52 | USB_DP | USB_DP |
| 53 | +3V3 | USB_OTP_VDD |
| 54 | +3V3 | QSPI_IOVDD |
| 55 | QSPI_SD3 | QSPI_SD3 |
| 56 | QSPI_SCLK | QSPI_SCLK |
| 57 | QSPI_SD0 | QSPI_SD0 |
| 58 | QSPI_SD2 | QSPI_SD2 |
| 59 | QSPI_SD1 | QSPI_SD1 |
| 60 | QSPI_SS | QSPI_SS |
| 61 | GND | EP |

### U12，TPS61040DBVR（C7722）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | HV_SW | SW |
| 2 | GND | GND |
| 3 | HV_FB | FB |
| 4 | HV_EN | EN |
| 5 | VSYS | VIN |

### U13，TSV912IDT（C1509138）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | TA_X11 | （沒有這個編號） |
| 2 | TA_FB1 | （沒有這個編號） |
| 3 | TA_INP | （沒有這個編號） |
| 4 | GND | （沒有這個編號） |
| 5 | TA_X11 | （沒有這個編號） |
| 6 | TA_FB2 | （沒有這個編號） |
| 7 | TA_X121 | （沒有這個編號） |
| 8 | +3V3A_TA | （沒有這個編號） |

### U14，TSV912IDT（C1509138）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | TB_OUT1 | （沒有這個編號） |
| 2 | TB_FB1 | （沒有這個編號） |
| 3 | TB_A | （沒有這個編號） |
| 4 | GND | （沒有這個編號） |
| 5 | TB_B | （沒有這個編號） |
| 6 | TB_FB2 | （沒有這個編號） |
| 7 | TB_OUT2 | （沒有這個編號） |
| 8 | +3V3A_TB | （沒有這個編號） |

### U15，TLV3202AIDR（C129325）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | TRNGB_COMP1 | （沒有這個編號） |
| 2 | TB_VREF | （沒有這個編號） |
| 3 | TB_A | （沒有這個編號） |
| 4 | GND | -V |
| 5 | TB_B | +IN B |
| 6 | TB_VREF | -IN B |
| 7 | TRNGB_COMP2 | OUT B |
| 8 | +3V3A_TB | +V |

### U16，SN74LVC1G66DBVR（C133643）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | TB_SW1_IN | A |
| 2 | TB_A | B |
| 3 | GND | GND |
| 4 | TRNGB_SW1EN | C |
| 5 | +3V3A_TB | VCC |

### U17，SN74LVC1G66DBVR（C133643）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | TB_SW2_IN | A |
| 2 | TB_B | B |
| 3 | GND | GND |
| 4 | TRNGB_SW2EN | C |
| 5 | +3V3A_TB | VCC |

### U18，SN74LVC1G14DBVR（C7835）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | （不接） | N.C |
| 2 | TC_RC | A |
| 3 | GND | GND |
| 4 | TC_OUT | Y |
| 5 | +3V3A_TC | VCC |

### U19，TLP2361(TPL,E（C107626）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | OPTO_A | AN |
| 3 | OPTO_K | CAT |
| 4 | GND | GND |
| 5 | OPTO_OUT | VO |
| 6 | +3V3 | VCC |

### Y1，ABM8-272-T3（C20625731）

| 焊墊 | 板上的網路 | JLCPCB 符號的腳名 |
|---|---|---|
| 1 | XIN | 1 |
| 2 | GND | GND |
| 3 | XTAL_R | 3 |
| 4 | GND | GND |
