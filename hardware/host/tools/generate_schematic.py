#!/usr/bin/env python3
"""Generate the seed-trng host schematic for KiCad 10.

Run with any Python 3. Refuses to overwrite existing .kicad_sch files unless
--force is given, because the files are the master copy once edited in KiCad.

The circuit follows section 3.7 of ../../DESIGN.md. Every pin's net is written
here; the drawing is label-based, so nets join by name across sheets.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "common"))
from sch_kit import Kit, R0402, C0402, R0603, C0603, C0805, SOT23, SOT23_5, D_SOD, HDR, TP_PAD  # noqa: E402
from sch_lib import Project, Sheet  # noqa: E402

PROJECT = "host"
LOCAL = "seed_trng"
VERSION = 20250114

SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
C0402_GAP = "seed_trng:C_0402_1005Metric_Gap0.56mm"

P = Project(PROJECT, company="Seed TRNG host, PoC", date="2026-11-27")
K = Kit(P, LOCAL)
R, C, L, D, TP, part, conn = K.R, K.C, K.L, K.D, K.TP, K.part, K.conn

pi, po, inp, out, pa, nc = "power_in", "power_out", "input", "output", "passive", "no_connect"

# ------------------------------------------------------------- custom symbols
K.custom("TPS60150", "U", [
    ("VIN", 2, pi), ("ENA", 6, inp), None, ("CP+", 4, pa), ("CP-", 5, pa),
], [
    ("VOUT", 3, po), None, None, None, ("GND", [1, 7], pi),
], "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm", "https://www.ti.com/lit/gpn/TPS60150",
    "5 V 140 mA charge pump, DRV 6-pin WSON. Pad 7 is the thermal pad.")

K.custom("TLV3202", "U", [
    ("1IN+", 3, inp), ("1IN-", 2, inp), None, ("2IN+", 5, inp), ("2IN-", 6, inp),
], [
    ("VCC", 8, pi), ("1OUT", 1, out), None, ("2OUT", 7, out), ("GND", 4, pi),
], SOIC8, "https://www.ti.com/lit/gpn/TLV3202", "Dual 40 ns push-pull comparator, SOIC-8")

K.custom("TLP2361", "U", [
    ("A", 1, pa), None, ("K", 3, pa),
], [
    ("VCC", 6, pi), ("VO", 5, out), ("GND", 4, pi),
], "Package_SO:Toshiba_SOIC-5-6_4.4x3.6mm_P1.27mm",
    "https://toshiba.semicon-storage.com/info/TLP2361_datasheet_en_20151102.pdf",
    "15 MBd logic-output optocoupler, inverting. LED on gives VO low.")

K.custom("BAS16L", "D", [("A", 1, pa)], [("K", 3, pa), ("NC", 2, nc)], SOT23,
         "https://www.onsemi.com/pdf/datasheet/bas16lt1-d.pdf", "Switching diode, SOT-23, anode 1, cathode 3")

# TPS2121: two inputs, one output. Pin numbers from the datasheet's pin table (RUX package). OUT, ST, ILM
# and SS are drawn passive: OUT feeds a rail that has no other source, and ST is tied to ground here.
K.custom("TPS2121", "U", [
    ("IN1", 7, pi), ("IN2", 2, pi), None, ("OV1", 5, inp), ("OV2", 4, inp), None, ("PR1", 6, inp), ("CP2", 3, inp),
], [
    ("OUT", [1, 8], pa), None, ("ST", 9, pa), None, ("ILM", 10, pa), ("SS", 11, pa), None, ("GND", 12, pi),
], "Package_DFN_QFN:Texas_VQFN-HR-12_2x2.5mm_P0.5mm", "https://www.ti.com/lit/gpn/TPS2121",
    "2.8 to 22 V power mux, two inputs, overvoltage cut-off, soft start, current limit, reverse blocking. RUX 12-pin.")

BAS16 = f"{LOCAL}:BAS16L"


def bas16(sh, ref, anode, cathode):
    return D(sh, BAS16, "BAS16LT1G", anode, cathode, ref=ref, fp=SOT23)


def tp(sh, net, ref=None):
    return TP(sh, net, ref=ref, fp=TP_PAD)


def lvc1g66(sh, ref, a, b, ctl, vcc):
    part(sh, ref, "74xGxx:74LVC1G66", "SN74LVC1G66DBVR", {"1": a, "2": b, "4": ctl}, fp=SOT23_5)
    part(sh, ref, "74xGxx:74LVC1G66", "SN74LVC1G66DBVR", {"VCC": vcc, "GND": "GND"}, fp=SOT23_5, unit=2)
    C(sh, "100n", vcc)


def tsv912(sh, ref, amp1, amp2, vcc):
    lib = "Amplifier_Operational:TSV912IDT"
    for unit, (plus, minus, o) in ((1, amp1), (2, amp2)):
        nums = {1: ("3", "2", "1"), 2: ("5", "6", "7")}[unit]
        part(sh, ref, lib, "TSV912IDT", {nums[0]: plus, nums[1]: minus, nums[2]: o}, fp=SOIC8, unit=unit)
    part(sh, ref, lib, "TSV912IDT", {"V+": vcc, "V-": "GND"}, fp=SOIC8, unit=3)
    C(sh, "100n", vcc)


# --------------------------------------------------------------------- sheets
pw = Sheet(P, "power", "USB-C inlets, supply ORing and rails", "A3")
fw = Sheet(P, "fwport", "FW port: detect, reset, boot strap, data switch", "A3")
mc = Sheet(P, "mcu", "RP2354A core", "A2")
ta = Sheet(P, "trng_a", "TRNG A: avalanche noise", "A3")
tb = Sheet(P, "trng_b", "TRNG B: Infinite Noise", "A3")
tc = Sheet(P, "trng_c", "TRNG C: oscillator jitter", "A4")
ui = Sheet(P, "ui", "Display, buttons and pogo input", "A3")

# ====================================================================== power
pw.section("USB-C inlets", ["J1 PWR is power only: no data pins exist on the part. J2 FW carries D+/D-.",
                            "Each inlet has only 1 uF, a 50 V part. Hot-plug ringing there meets only the mux, which takes 24 V."])
part(pw, "J1", "Connector:USB_C_Receptacle_PowerOnly_6P", "USB4125-GF-A-0190",
     {"VBUS": "VBUS_PWR", "CC1": "CC1_PWR", "CC2": "CC2_PWR", "GND": "GND", "SHIELD": "GND"},
     fp="Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x-0190_6P_TopMnt_Horizontal", note="PWR inlet")
R(pw, "5.1k", "CC1_PWR", "GND")
R(pw, "5.1k", "CC2_PWR", "GND")
R(pw, "10k", "VBUS_PWR", "GND", note="bleed")
C(pw, "1u 50V", "VBUS_PWR")
part(pw, "J2", "Connector:USB_C_Receptacle_USB2.0_16P", "USB4105-GF-A",
     {"VBUS": "VBUS_FW", "CC1": "CC1_FW", "CC2": "CC2_FW", "D+": "USB_FW_DP", "D-": "USB_FW_DM",
      "SBU1": None, "SBU2": None, "GND": "GND", "SHIELD": "GND"},
     fp="Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", note="FW inlet")
R(pw, "5.1k", "CC1_FW", "GND")
R(pw, "5.1k", "CC2_FW", "GND")
R(pw, "10k", "VBUS_FW", "GND", note="bleed")
C(pw, "1u 50V", "VBUS_FW")

pw.section("Supply mux, TPS2121",
           ["PR1 and CP2 at ground: IN2, the FW inlet, feeds VSYS unless it is more than about 0.3 V (0 to 0.6 V) below IN1.",
            "The inlet that is not selected is blocked, so neither socket ever feeds the other.",
            "OV: an inlet is cut off above 5.75 V typical, 5.47 to 5.97 V over tolerance, with 0.1 % resistors.",
            "The parts on VSYS take 6 V (LP5907) and 7 V (TPS61040) at most; the mux itself takes 24 V.",
            "SS: 100 nF ramps VSYS at about 780 V/s, so the capacitors behind it draw about 30 mA at plug-in.",
            "ILM: 100 k limits the output to about 1.2 A, the lowest setting."])
part(pw, "U1", f"{LOCAL}:TPS2121", "TPS2121RUXR",
     {"IN1": "VBUS_PWR", "IN2": "VBUS_FW", "OUT": "VSYS", "OV1": "OV_PWR", "OV2": "OV_FW", "PR1": "GND", "CP2": "GND",
      "ST": "GND", "ILM": "MUX_ILM", "SS": "MUX_SS", "GND": "GND"}, note="JLCPCB C485916")
R(pw, "44.2k 0.1%", "VBUS_PWR", "OV_PWR", note="OV1 divider, top")
R(pw, "10k 0.1%", "OV_PWR", "GND", note="OV1 divider, bottom")
R(pw, "1", "VSYS", "VSYS_DAMP", note="damper")
C(pw, "10u", "VSYS_DAMP", fp=C0805)
# These four have fixed references, so that the numbers of all the parts after them stay as they were.
R(pw, "44.2k 0.1%", "VBUS_FW", "OV_FW", ref="R60", note="OV2 divider, top")
R(pw, "10k 0.1%", "OV_FW", "GND", ref="R61", note="OV2 divider, bottom")
R(pw, "100k", "MUX_ILM", "GND", ref="R62", note="current limit about 1.2 A")
C(pw, "100n", "MUX_SS", ref="C62", note="soft start about 780 V/s")

pw.section("Regulators", ["U3 TLV761: 1117 pinout, made for ceramic capacitors (1 to 220 uF, ESR 2 to 500 mOhm).",
                          "Dropout at 150 mA is about 0.2 V typical, 0.33 V worst case by my estimate: 3.3 V holds down to about 3.65 V on VSYS.",
                          "U4 EN is tied to +3V3: it has an internal pull-down, and this makes +3V3A follow +3V3.",
                          "U5 feeds the display only and is off until LCD_5V_EN is driven high."])
C(pw, "4.7u", "VSYS", fp=C0805)
part(pw, "U3", "Regulator_Linear:TLV76133DCY", "TLV76133DCYR", {"VI": "VSYS", "VO": "+3V3", "GND": "GND"},
     note="JLCPCB C7527500")
C(pw, "10u", "+3V3", fp=C0805)
C(pw, "1u", "VSYS")
part(pw, "U4", "Regulator_Linear:LP5907MFX-3.3", "LP5907MFX-3.3/NOPB",
     {"IN": "VSYS", "EN": "+3V3", "OUT": "+3V3A", "GND": "GND"})
C(pw, "2.2u", "+3V3A")
C(pw, "4.7u 10V", "+3V3")
part(pw, "U5", f"{LOCAL}:TPS60150", "TPS60150DRVR",
     {"VIN": "+3V3", "ENA": "LCD_5V_EN", "CP+": "CP_P", "CP-": "CP_N", "VOUT": "+5V_LCD", "GND": "GND"})
C(pw, "1u", "CP_P", "CP_N", note="flying")
C(pw, "4.7u 10V", "+5V_LCD")
R(pw, "100k", "LCD_5V_EN", "GND")

pw.section("Analog rail split", "One RC per noise source. Total on the LP5907 output is 7.6 uF, under its 10 uF limit.")
R(pw, "10", "+3V3A", "+3V3A_TA")
C(pw, "2.2u", "+3V3A_TA")
R(pw, "10", "+3V3A", "+3V3A_TB")
C(pw, "2.2u", "+3V3A_TB")
R(pw, "100", "+3V3A", "+3V3A_TC")
C(pw, "1u", "+3V3A_TC")

pw.section("Monitor and test points")
R(pw, "47k", "VSYS", "VSYS_MON")
R(pw, "47k", "VSYS_MON", "GND")
C(pw, "100n", "VSYS_MON")
for net in ("VBUS_PWR", "VBUS_FW", "VSYS", "+3V3", "+3V3A", "+5V_LCD", "GND"):
    tp(pw, net)

# ===================================================================== fwport
fw.section("FW port detect", ["FW_PRESENT is high while VBUS_FW is present. It alone drives the reset pulse,",
                              "the boot strap and the data switches, so they cannot disagree.",
                              "D6 clamps FW_SENSE to +3V3 plus a diode: at 24 V on the inlet 0.2 mA flows into +3V3."])
R(fw, "100k", "VBUS_FW", "FW_SENSE")
C(fw, "100n", "FW_SENSE")
# U9 takes 6.5 V at most on its input and the inlet may see up to 24 V: D6 holds FW_SENSE one diode above +3V3.
bas16(fw, "D6", "FW_SENSE", "+3V3")
part(fw, "U9", "74xGxx:SN74LVC1G14DBV", "SN74LVC1G14DBVR", {"2": "FW_SENSE", "4": "FW_PRESENT_N", "VCC": "+3V3", "GND": "GND"})
C(fw, "100n", "+3V3")
part(fw, "U10", "74xGxx:SN74LVC1G14DBV", "SN74LVC1G14DBVR", {"2": "FW_PRESENT_N", "4": "FW_PRESENT", "VCC": "+3V3", "GND": "GND"})
C(fw, "100n", "+3V3")
tp(fw, "FW_PRESENT")

fw.section("Reset pulse and boot strap",
           ["Q2 pulls RUN low for about 80 to 135 ms on the rising edge of FW_PRESENT; at least 45 ms when the plug",
            "is pulled and put back at once, because C18 then starts a diode drop below ground.",
            "Q1 pulls QSPI_SS low about 1.4 to 2.9 ms after the edge, after the flash has been deselected.",
            "BSS138: threshold 0.85 to 1.5 V. With the 2N7002 (1.0 to 2.5 V) RUN could be released before the strap was on.",
            "R63 keeps the charge of C18 from going through the output of U10 in one pulse."])
R(fw, "1k", "FW_PRESENT", "RST_C", ref="R63", note="limits the current of C18 through U10")
C(fw, "1u", "RST_C", "Q2_G")
R(fw, "100k", "Q2_G", "GND")
bas16(fw, "D1", "GND", "Q2_G")
part(fw, "Q2", "Transistor_FET:BSS138", "BSS138LT1G", {"G": "Q2_G", "S": "GND", "D": "RUN"}, note="JLCPCB C82045")
R(fw, "47k", "FW_PRESENT", "Q1_G")
C(fw, "100n", "Q1_G")
part(fw, "Q1", "Transistor_FET:BSS138", "BSS138LT1G", {"G": "Q1_G", "S": "GND", "D": "Q1_D"}, note="JLCPCB C82045")
R(fw, "1k", "Q1_D", "QSPI_SS")

fw.section("Data lines", ["Open unless FW_PRESENT is high, so the application firmware never has a data path.",
                          "22 ohm instead of the reference 27 ohm, to allow for the switch resistance."])
part(fw, "U6", "Power_Protection:TPD2E2U06DRL", "TPD2E2U06DRLR",
     {"3": "USB_FW_DP", "5": "USB_FW_DM", "4": "GND", "1": None, "2": None})
lvc1g66(fw, "U7", "USB_FW_DP", "USB_SW_DP", "FW_PRESENT", "+3V3")
lvc1g66(fw, "U8", "USB_FW_DM", "USB_SW_DM", "FW_PRESENT", "+3V3")
R(fw, "22", "USB_SW_DP", "USB_DP")
R(fw, "22", "USB_SW_DM", "USB_DM")

# ======================================================================== mcu
mc.section("RP2354A", ["Raspberry Pi Minimal reference design without the external flash and R10.",
                       "Unused GPIO are left open."])
gpio = {0: "UART_TX", 1: "UART_RX", 6: "TRNGB_SW1EN", 7: "TRNGB_SW2EN", 8: "TRNGB_COMP1", 9: "TRNGB_COMP2",
        10: "TRNGC_OSC", 12: "POGO_RX", 13: "HV_EN", 14: "BTN_A", 15: "BTN_B", 16: "LCD_5V_EN",
        17: "LCD_SCS", 18: "LCD_SCLK", 19: "LCD_SI", 20: "LCD_EXTCOMIN", 21: "LCD_DISP"}
nets = {f"GPIO{n}": net for n, net in gpio.items()}
nets.update({f"GPIO{n}": None for n in range(26) if n not in gpio})
nets.update({"GPIO26/ADC0": "TRNGA_ADC_X121", "GPIO27/ADC1": "VHV_MON", "GPIO28/ADC2": "VSYS_MON",
             "GPIO29/ADC3": "TRNGA_ADC_X11",
             "IOVDD": "+3V3", "DVDD": "+1V1", "ADC_AVDD": "+3V3", "USB_OTP_VDD": "+3V3", "QSPI_IOVDD": "+3V3",
             "VREG_VIN": "+3V3", "VREG_AVDD": "VREG_AVDD", "VREG_LX": "VREG_LX", "VREG_FB": "+1V1",
             "VREG_PGND": "GND", "GND": "GND",
             "XIN": "XIN", "XOUT": "XOUT", "SWCLK": "SWCLK", "SWDIO": "SWDIO", "RUN": "RUN",
             "USB_DP": "USB_DP", "USB_DM": "USB_DM",
             "~{QSPI_SS}": "QSPI_SS", "QSPI_SCLK": "QSPI_SCLK", "QSPI_SD0": "QSPI_SD0", "QSPI_SD1": "QSPI_SD1",
             "QSPI_SD2": "QSPI_SD2", "QSPI_SD3": "QSPI_SD3"})
# The footprint is KiCad's with another exposed pad: paste and solder mask leave room for the nine ground vias
# that stand in it, see make_footprints.py.
part(mc, "U11", "MCU_RaspberryPi:RP2354A", "RP2354A", nets,
     fp=f"{LOCAL}:QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm_Vias1.2mm")

mc.section("Core regulator", ["Layout must follow the Raspberry Pi reference closely. L1 has a polarity mark.",
                              "These five parts are 0402 on the lands of the Raspberry Pi minimal design, so the copper can be the same."])
C(mc, "4.7u", "+3V3", fp=C0402_GAP, note="CIN, VREG_VIN")
L(mc, "3.3u AOTA-B201610S3R3-101-T", "+1V1", "VREG_LX", ref="L1", fp=f"{LOCAL}:L_Abracon_AOTA-B201610S",
  note="Pad 1 is the polarity dot and goes to the output capacitor, as in RP2350 datasheet figure 26.")
C(mc, "4.7u", "+1V1", fp=C0402_GAP, note="COUT")
R(mc, "33", "+3V3", "VREG_AVDD", fp=R0402, note="RFILT")
C(mc, "4.7u", "VREG_AVDD", fp=C0402, note="CFILT")

mc.section("Decoupling", "One 100 nF per supply pin. USB_OTP_VDD and QSPI_IOVDD share one, as in the reference.")
for _ in range(8):
    C(mc, "100n", "+3V3")
for _ in range(3):
    C(mc, "100n", "+1V1")

mc.section("Crystal")
part(mc, "Y1", "Device:Crystal_GND24", "12MHz ABM8-272-T3", {"1": "XIN", "3": "XTAL_R", "G": "GND"},
     fp="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm")
R(mc, "1k", "XOUT", "XTAL_R")
C(mc, "15p", "XIN")
C(mc, "15p", "XTAL_R")

mc.section("Debug and test points", ["QSPI pads let an external programmer read the in-package flash while RUN is held low."])
# Surface-mount headers: nothing comes through to the front of the board, where the display and the buttons are.
HDR_SMD = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical_SMD_Pin1Left"
conn(mc, "J3", "SWD", ["SWCLK", "GND", "SWDIO"], fp=HDR_SMD)
conn(mc, "J4", "UART", ["UART_TX", "UART_RX", "GND"], fp=HDR_SMD)
for net in ("RUN", "QSPI_SS", "QSPI_SCLK", "QSPI_SD0", "QSPI_SD1", "QSPI_SD2", "QSPI_SD3"):
    tp(mc, net)

# ===================================================================== trng_a
ta.section("Boost to about 16.3 V", ["Low-value feedback divider: the FB bias current is up to 1 uA.",
                                     "HV_EN low leaves VHV at VSYS minus a diode drop, below breakdown."])
C(ta, "4.7u", "VSYS", fp=C0805)
part(ta, "U12", "Regulator_Switching:TPS61040DBV", "TPS61040DBVR",
     {"VIN": "VSYS", "SW": "HV_SW", "FB": "HV_FB", "EN": "HV_EN", "GND": "GND"})
L(ta, "10u SRN4018-100M", "VSYS", "HV_SW", ref="L2", fp="Inductor_SMD:L_Bourns-SRN4018", note="Bourns, Isat 1.4 A")
D(ta, "Diode:MBR0530", "MBR0530T1G", "HV_SW", "VHV", ref="D2", fp=D_SOD)
C(ta, "1u 50V", "VHV", fp=C0805)
R(ta, "220k", "VHV", "HV_FB")
R(ta, "18k", "HV_FB", "GND")
C(ta, "4.7n 50V", "VHV", "HV_FB", note="feed-forward")
R(ta, "100k", "HV_EN", "GND")

ta.section("Filter and noise source", ["Fit one of R_Z (Zener) or R_Q (transistor B-E junction). Both footprints are on the PoC board.",
                                       "The 100k bias resistor is a tuning position, 47k to 220k."])
R(ta, "10k", "VHV", "VHV_F1")
C(ta, "1u 50V", "VHV_F1", fp=C0805)
R(ta, "10k", "VHV_F1", "VHV_F2")
C(ta, "1u 50V", "VHV_F2", fp=C0805)
R(ta, "100k", "VHV_F2", "NOISE", note="bias, tune")
R(ta, "0", "NOISE", "NOISE_Z", note="fit for Zener")
part(ta, "D3", "Diode:BZX84Cxx", "BZX84C12LT1G", {"K": "NOISE_Z", "A": "GND"})
R(ta, "0", "NOISE", "NOISE_Q", dnp=True, note="fit for transistor")
part(ta, "Q3", "Transistor_BJT:MMBT3904", "MMBT3904LT1G", {"E": "NOISE_Q", "B": "GND", "C": None})

ta.section("Amplifier, two stages of 11", ["Pass band about 7 kHz to 470 kHz. DC gain is 1, outputs rest at half of +3V3A_TA.",
                                           "TA_MID is this block's own reference and is not shared with TRNG B."])
C(ta, "1n C0G 50V", "NOISE", "TA_AC")
R(ta, "10k", "TA_AC", "TA_INP", note="place at the op-amp pin")
R(ta, "100k", "TA_INP", "TA_MID")
R(ta, "100k", "+3V3A_TA", "TA_MID")
R(ta, "100k", "TA_MID", "GND")
C(ta, "1u", "TA_MID")
tsv912(ta, "U13", ("TA_INP", "TA_FB1", "TA_X11"), ("TA_X11", "TA_FB2", "TA_X121"), "+3V3A_TA")
R(ta, "100k", "TA_X11", "TA_FB1")
R(ta, "10k", "TA_FB1", "TA_G1")
C(ta, "2.2n C0G", "TA_G1")
R(ta, "100k", "TA_X121", "TA_FB2")
R(ta, "10k", "TA_FB2", "TA_G2")
C(ta, "2.2n C0G", "TA_G2")
R(ta, "1k", "TA_X11", "TRNGA_ADC_X11")
R(ta, "1k", "TA_X121", "TRNGA_ADC_X121")

ta.section("High-voltage monitor and test points")
R(ta, "220k", "VHV", "VHV_MON")
R(ta, "33k", "VHV_MON", "GND")
C(ta, "10n", "VHV_MON")
for net in ("VHV", "TA_X11", "TA_X121"):
    tp(ta, net)
# A ground pad 2.54 mm from each analog test pad, for the ground lead of a probe. Fixed references, so that
# the numbers of the pads after them stay as they were.
for ref in ("TP22", "TP23", "TP24"):
    tp(ta, "GND", ref=ref)

# ===================================================================== trng_b
tb.section("Infinite Noise multiplier", ["Topology and values follow the original infnoise schematic.",
                                         "Each stage: out = 1.82 x in - 0.82 x comparator output.",
                                         "SW2 closed: B follows amp 1. SW1 closed: A follows amp 2. Never both.",
                                         "Read COMP1 at the end of the SW2 phase and COMP2 at the end of the SW1 phase."])
tsv912(tb, "U14", ("TB_A", "TB_FB1", "TB_OUT1"), ("TB_B", "TB_FB2", "TB_OUT2"), "+3V3A_TB")
R(tb, "8.2k", "TB_OUT1", "TB_FB1")
R(tb, "10k", "TB_FB1", "TRNGB_COMP1")
R(tb, "8.2k", "TB_OUT2", "TB_FB2")
R(tb, "10k", "TB_FB2", "TRNGB_COMP2")
R(tb, "10k", "TB_OUT1", "+3V3A_TB", note="keeps the loop off the bottom rail")
R(tb, "10k", "TB_OUT2", "GND", dnp=True, note="option against the top rail")
part(tb, "U15", f"{LOCAL}:TLV3202", "TLV3202AIDR",
     {"1IN+": "TB_A", "1IN-": "TB_VREF", "1OUT": "TRNGB_COMP1",
      "2IN+": "TB_B", "2IN-": "TB_VREF", "2OUT": "TRNGB_COMP2", "VCC": "+3V3A_TB", "GND": "GND"})
C(tb, "100n", "+3V3A_TB")

tb.section("Hold capacitors and switches", ["33 ohm isolates the op-amp outputs from the 220 pF. It is outside the feedback loop.",
                                            "No test points on TB_A and TB_B: probe capacitance would disturb the hold."])
R(tb, "33", "TB_OUT2", "TB_SW1_IN")
lvc1g66(tb, "U16", "TB_SW1_IN", "TB_A", "TRNGB_SW1EN", "+3V3A_TB")
C(tb, "220p C0G", "TB_A")
R(tb, "33", "TB_OUT1", "TB_SW2_IN")
lvc1g66(tb, "U17", "TB_SW2_IN", "TB_B", "TRNGB_SW2EN", "+3V3A_TB")
C(tb, "220p C0G", "TB_B")
R(tb, "100k", "TRNGB_SW1EN", "GND")
R(tb, "100k", "TRNGB_SW2EN", "GND")

tb.section("Reference and test points")
R(tb, "10k", "+3V3A_TB", "TB_VREF")
R(tb, "10k", "TB_VREF", "GND")
C(tb, "10n", "TB_VREF")
tp(tb, "TB_OUT1")
tp(tb, "TB_OUT2")
for ref in ("TP25", "TP26"):
    tp(tb, "GND", ref=ref)

# ===================================================================== trng_c
tc.section("Relaxation oscillator, about 37 to 56 kHz",
           ["Guard the TC_RC node and keep it away from GPIO6 to GPIO10 and from L2.",
            "Measure with TRNG B stopped and the boost off."])
part(tc, "U18", "74xGxx:SN74LVC1G14DBV", "SN74LVC1G14DBVR", {"2": "TC_RC", "4": "TC_OUT", "VCC": "+3V3A_TC", "GND": "GND"})
C(tc, "100n", "+3V3A_TC")
R(tc, "100k", "TC_OUT", "TC_RC")
C(tc, "220p C0G", "TC_RC")
R(tc, "1k", "TC_OUT", "TRNGC_OSC")
tp(tc, "TRNGC_OSC")
tp(tc, "GND", ref="TP27")

# ========================================================================= ui
ui.section("Display LS027B7DH01", ["Signals must stay low while +5V_LCD is off. EXTMODE high selects the EXTCOMIN pin.",
                                   "The display is on the other side of the board. Its FPC wraps round the edge of the notch",
                                   "and enters J5 from the south, contacts toward the board.",
                                   "J5 contact n meets display terminal 11 - n: seen from the front with the FPC pointing down,",
                                   "display terminal 1 is at the right. Two shipped boards with this display agree on that side:",
                                   "Adafruit's breakout and SQFMI's Beepy. Beepy uses this same connector for it."])
LCD_TERMINALS = ["LCD_SCLK", "LCD_SI", "LCD_SCS", "LCD_EXTCOMIN", "LCD_DISP", "+5V_LCD", "+5V_LCD", "+5V_LCD", "GND", "GND"]
conn(ui, "J5", "FH34SRJ-10S-0.5SH(50)", LCD_TERMINALS[::-1],
     fp=f"{LOCAL}:Hirose_FH34SRJ-10S-0.5SH_1x10-1MP_P0.50mm_Horizontal", status="candidate",
     note="Contacts on both sides. Contact 1 is display terminal 10 (VSSA), contact 10 is terminal 1 (SCLK).")
C(ui, "560p", "LCD_DISP")
C(ui, "100n", "+5V_LCD", note="VDDA")
C(ui, "1u 16V", "+5V_LCD", note="VDD")

ui.section("Buttons", "Internal pull-ups in the MCU.")
for ref, net in (("SW1", "BTN_A"), ("SW2", "BTN_B")):
    ui.place(ref, "Switch:SW_Push", "B3FS-1000P", {"1": net, "2": "GND"},
             fp=f"{LOCAL}:SW_Tactile_6x6mm_SMD_4Lead_Span8-9mm_HandSolder", status="candidate",
             note="Omron, 3.1 mm high. The lands take other 6 x 6 mm switches too.")

ui.section("Pogo input", ["Module to host only. The module drives the LED from 3.3 V: 2.7 to 4.8 mA.",
                          "D5 clamps between the two contacts, not to ground, so the isolation is kept.",
                          "J6 is the flat-contact half of a magnetic pogo connector, right angle, facing out of the",
                          "south edge. The module carries the half with the spring pins. Its two magnets are one N and",
                          "one S, so the halves hold only one way round; the magnets connect to nothing."])
conn(ui, "J6", "18061-S10022BC302R", ["POGO_P", "POGO_N"],
     fp=f"{LOCAL}:LXWCONN_18061-S10022BC302R_1x02_P2.80mm_Horizontal", status="candidate",
     note="LXWCONN, JLCPCB C55509467. Contact 1 is beside the N magnet. Mate: 18061-P10022BC302R, C55509471. "
          "Solder by hand.")
part(ui, "D5", "Diode:ESD9B5.0ST5G", "ESD9B5.0ST5G", {"A1": "POGO_P", "A2": "POGO_N"},
     note="bidirectional TVS, 5 V stand-off, across the contacts only")
R(ui, "220", "POGO_P", "OPTO_A")
R(ui, "220", "POGO_N", "OPTO_K")
bas16(ui, "D4", "OPTO_K", "OPTO_A")
part(ui, "U19", f"{LOCAL}:TLP2361", "TLP2361(TPL,E",
     {"A": "OPTO_A", "K": "OPTO_K", "VCC": "+3V3", "VO": "OPTO_OUT", "GND": "GND"})
C(ui, "100n", "+3V3", note="within 1 cm of U19")
# The output of U19 may carry 10 mA at most. 1k keeps a GPIO12 set to output by mistake from exceeding that,
# and stands between the outside contacts and the MCU pin.
R(ui, "1k", "OPTO_OUT", "POGO_RX", ref="R64", note="protects U19 and GPIO12 from each other")

ui.section("Mechanical", ["Four M2.5 holes without copper, three fiducials and three tooling holes for assembly.",
                          "None is in the BOM."])
for ref in ("H1", "H2", "H3", "H4"):
    ui.place(ref, "Mechanical:MountingHole", "M2.5", {}, fp="MountingHole:MountingHole_2.7mm_M2.5",
             status="candidate", in_bom=False)
for ref in ("FID1", "FID2", "FID3"):
    ui.place(ref, "Mechanical:Fiducial", "Fiducial", {}, fp="Fiducial:Fiducial_1mm_Mask2mm", status="candidate",
             in_bom=False)
# JLCPCB's assembly line holds the board by tooling holes and drills its own, wherever it likes, if there are none.
for ref in ("TH1", "TH2", "TH3"):
    ui.place(ref, "Mechanical:MountingHole", "tooling hole 1.152", {}, fp=f"{LOCAL}:ToolingHole_JLCPCB_1.152mm",
             status="candidate", in_bom=False)

# --------------------------------------------------------------------- output
SUMMARY = {
    "power": "J1 J2 U1-U5. Two USB-C inlets, ideal-diode ORing, 3.3 V, analog 3.3 V, display 5 V.",
    "fwport": "U6-U10 Q1 Q2. FW_PRESENT, RUN pulse, QSPI_SS strap, D+/D- switches.",
    "mcu": "U11 Y1 L1 J3 J4. RP2354A, core regulator, crystal, SWD, UART, QSPI test pads.",
    "trng_a": "U12 U13 L2 D3 Q3. Boost, Zener or transistor noise source, two gain taps to the ADC.",
    "trng_b": "U14-U17. Modular entropy multiplier, two phases driven by PIO.",
    "trng_c": "U18. Schmitt RC oscillator timed by PIO.",
    "ui": "J5 SW1 SW2 U19 D5 H1-H4. Memory LCD, two buttons, optocoupler input from the pogo contacts, mounting holes.",
}
NOTES = [
    ("Rails", ["VSYS about 5 V from the higher USB-C inlet. +3V3 digital. +3V3A analog, split into _TA _TB _TC.",
               "+5V_LCD only when LCD_5V_EN is high. VHV about 16.3 V only when HV_EN is high. +1V1 from the MCU's own regulator."]),
    ("FW port sequence", ["VBUS_FW up, FW_PRESENT high about 5 ms later: RUN goes low and the D+/D- switches close in the same instant.",
                          "QSPI_SS is pulled low 2 to 7 ms later. RUN is released after 30 to 120 ms and the ROM enters the USB bootloader."]),
    ("Before fabrication", ["Paper design, not simulated or measured. See DESIGN.md section 9 for what the PoC must confirm.",
                            "Not checked against real parts: the display with its FPC in J5, and the pogo connector J6."]),
]


# Net classes by name pattern. The classes and patterns here replace those in the project file on every run.
# Widths are the ones the board is routed with. The board minimum is 0.15 mm track and 0.15 mm clearance.
# The highest voltage is VHV, about 16 V, with the switch node a diode drop above it.
DEFAULT_CLASS = (0.2, 0.15, 0.6, 0.3)   # track width, clearance, via diameter, via drill
CLASSES = [  # name, track width, clearance, via diameter, via drill
    ("POWER_IN", 0.5, 0.2, 0.6, 0.3),     # the two inlets and VSYS: up to 0.5 A, 5 V with plug-in overshoot
    ("POWER_RAIL", 0.3, 0.15, 0.6, 0.3),  # regulated rails
    ("HV_SWITCH", 0.4, 0.25, 0.6, 0.3),   # boost switch node
    ("HV", 0.25, 0.25, 0.6, 0.3),         # 16 V nodes
    ("CORE_SWITCH", 0.2, 0.15, 0.6, 0.3), # VREG_LX: laid by hand after the Raspberry Pi reference
    ("USB_DATA", 0.2, 0.15, 0.6, 0.3),
    ("QUIET", 0.2, 0.25, 0.6, 0.3),       # high-impedance analog nodes: more room to their neighbours
    # The contacts for an outside module, up to the optocoupler. Among themselves the usual clearance; a rule
    # in host.kicad_dru keeps every other net 1.5 mm away.
    ("POGO_ISOLATED", 0.2, 0.15, 0.6, 0.3),
]
# One pattern per net: a net that matched two classes would make the class check ambiguous.
PATTERNS = [("POWER_IN", "VBUS_*"), ("POWER_IN", "VSYS"), ("POWER_IN", "VSYS_DAMP"),
            ("POWER_RAIL", "+3V3*"), ("POWER_RAIL", "+5V_LCD"), ("POWER_RAIL", "+1V1"), ("POWER_RAIL", "VREG_AVDD"),
            ("POWER_RAIL", "CP_P"), ("POWER_RAIL", "CP_N"),
            ("HV_SWITCH", "HV_SW"), ("HV", "VHV"), ("HV", "VHV_F1"), ("HV", "VHV_F2"),
            ("CORE_SWITCH", "VREG_LX"), ("USB_DATA", "USB_*"),
            ("QUIET", "NOISE*"), ("QUIET", "TA_AC"), ("QUIET", "TA_INP"), ("QUIET", "TB_A"), ("QUIET", "TB_B"),
            ("QUIET", "TC_RC"),
            ("POGO_ISOLATED", "POGO_P"), ("POGO_ISOLATED", "POGO_N"), ("POGO_ISOLATED", "OPTO_A"), ("POGO_ISOLATED", "OPTO_K"),
            ("POGO_ISOLATED", "unconnected-(D4-NC-Pad2)")]   # the unused pad of D4 stands among them


def netclass(name, track, clearance, via, drill, priority):
    return {"bus_width": 12, "clearance": clearance, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
            "name": name, "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": priority,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": track, "tuning_profile": "",
            "via_diameter": via, "via_drill": drill, "wire_width": 6}


def write_project_file():
    """Bring the net classes and patterns of the project file in line with this file.

    Everything else in an existing file, the board setup among it, is kept.
    """
    path = os.path.join(ROOT, f"{PROJECT}.kicad_pro")
    patterns = [{"netclass": n, "pattern": p} for n, p in PATTERNS]
    wanted = [netclass("Default", *DEFAULT_CLASS, 2147483647)]
    wanted += [netclass(*c, i) for i, c in enumerate(CLASSES)]
    project = {"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 3},
               "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []}, "sheets": [], "text_variables": {}}
    if os.path.exists(path):
        with open(path) as f:
            project = json.load(f)
    ns = project.setdefault("net_settings", {"meta": {"version": 5}, "net_colors": None, "netclass_assignments": None})
    have = {c["name"]: c for c in ns.get("classes", [])}
    ns["classes"] = [dict(have.get(c["name"], c), **{k: c[k] for k in ("track_width", "clearance", "via_diameter", "via_drill")})
                     for c in wanted]
    ns["netclass_patterns"] = patterns
    with open(path, "w") as f:
        json.dump(project, f, indent=2)
        f.write("\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="overwrite existing schematic files")
    args = ap.parse_args()
    K.write(ROOT, "Seed TRNG host", SUMMARY, NOTES, VERSION,
            os.path.join(HERE, "schematic_intent.json"), "Seed TRNG host symbols", force=args.force)
    write_project_file()


if __name__ == "__main__":
    main()
