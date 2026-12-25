"""Which JLCPCB part goes on which footprint of the host board. Plain data: fetch_jlc.py and export_fab.py read it.

A part of the board is found by its value and its footprint, as generate_schematic.py wrote them. The number
is JLCPCB's own (the "C number"): the BOM names the part by it and by nothing else, because the library has
other makers' parts under the same or nearly the same part numbers (DESIGN.md 3.6).

The rule that no active part may come from the red supply chain is judged by brand. Passives and mechanical
parts are outside it (DESIGN.md section 2); for those a part of JLCPCB's basic library is taken where one
has the dielectric and the voltage the schematic asks for, since a basic part costs no loading fee.

Every number, its maker and its stock were read from JLCPCB's parts library on 2026-11-29 (fetch_jlc.py
reads them again and export_fab.py refuses a part whose maker or part number is not the one written here).
"""

C0603, C0805, C0402 = "C_0603_1608Metric", "C_0805_2012Metric", "C_0402_1005Metric"
R0603, R0402 = "R_0603_1608Metric", "R_0402_1005Metric"

# (value, footprint): (C number, maker as the library spells it, part number, what it is)
PARTS = {
    # --- capacitors. A value without a voltage is on a 3.3 V or 1.1 V line (SCHEMATIC.md section 4).
    ("1u 50V", C0603): ("C15849", "Samsung Electro-Mechanics", "CL10A105KB8NNNC", "1 uF 50 V X5R 0603"),
    ("1u", C0603): ("C15849", "Samsung Electro-Mechanics", "CL10A105KB8NNNC", "1 uF 50 V X5R 0603"),
    ("1u 16V", C0603): ("C15849", "Samsung Electro-Mechanics", "CL10A105KB8NNNC", "1 uF 50 V X5R 0603"),
    ("10u", C0805): ("C15850", "Samsung Electro-Mechanics", "CL21A106KAYNNNE", "10 uF 25 V X5R 0805"),
    ("4.7u", C0805): ("C1779", "Samsung Electro-Mechanics", "CL21A475KAQNNNE", "4.7 uF 25 V X5R 0805"),
    ("2.2u", C0603): ("C23630", "Samsung Electro-Mechanics", "CL10A225KO8NNNC", "2.2 uF 16 V X5R 0603"),
    ("4.7u 10V", C0603): ("C19666", "Samsung Electro-Mechanics", "CL10A475KO8NNNC", "4.7 uF 16 V X5R 0603"),
    ("100n", C0603): ("C14663", "YAGEO", "CC0603KRX7R9BB104", "100 nF 50 V X7R 0603"),
    # The three capacitors of the core regulator. Raspberry Pi's minimal board has Murata
    # GRM155R60J475ME47D there: 4.7 uF, 6.3 V, X5R, 20 %, 0402. This one is the same but for 10 V.
    ("4.7u", C0402 + "_Gap0.56mm"): ("C23733", "Samsung Electro-Mechanics", "CL05A475MP5NRNC", "4.7 uF 10 V X5R 0402"),
    ("4.7u", C0402): ("C23733", "Samsung Electro-Mechanics", "CL05A475MP5NRNC", "4.7 uF 10 V X5R 0402"),
    ("15p", C0603): ("C1644", "Samsung Electro-Mechanics", "CL10C150JB8NNNC", "15 pF 50 V C0G 0603"),
    ("1u 50V", C0805): ("C28323", "Samsung Electro-Mechanics", "CL21B105KBFNNNE", "1 uF 50 V X7R 0805"),
    ("4.7n 50V", C0603): ("C53987", "FH (Guangdong Fenghua Advanced Tech)", "0603B472K500NT", "4.7 nF 50 V X7R 0603"),
    ("10n", C0603): ("C57112", "FH (Guangdong Fenghua Advanced Tech)", "0603B103K500NT", "10 nF 50 V X7R 0603"),
    # C0G where the schematic asks for it: the basic library's 220 pF and 1 nF are X7R.
    ("1n C0G 50V", C0603): ("C106246", "YAGEO", "CC0603JRNPO9BN102", "1 nF 50 V C0G 0603"),
    ("2.2n C0G", C0603): ("C107043", "YAGEO", "CC0603JRNPO9BN222", "2.2 nF 50 V C0G 0603"),
    ("220p C0G", C0603): ("C106210", "YAGEO", "CC0603JRNPO9BN221", "220 pF 50 V C0G 0603"),
    ("560p", C0603): ("C107054", "YAGEO", "CC0603JRNPO9BN561", "560 pF 50 V C0G 0603"),
    # --- resistors, 1 % thick film unless the value says otherwise
    ("5.1k", R0603): ("C23186", "UNI-ROYAL(Uniroyal Elec)", "0603WAF5101T5E", "5.1 k 1 % 0603"),
    ("10k", R0603): ("C25804", "UNI-ROYAL(Uniroyal Elec)", "0603WAF1002T5E", "10 k 1 % 0603"),
    ("100k", R0603): ("C25803", "UNI-ROYAL(Uniroyal Elec)", "0603WAF1003T5E", "100 k 1 % 0603"),
    ("1k", R0603): ("C21190", "UNI-ROYAL(Uniroyal Elec)", "0603WAF1001T5E", "1 k 1 % 0603"),
    ("1", R0603): ("C22936", "UNI-ROYAL(Uniroyal Elec)", "0603WAF100KT5E", "1 ohm 1 % 0603"),
    ("10", R0603): ("C22859", "UNI-ROYAL(Uniroyal Elec)", "0603WAF100JT5E", "10 ohm 1 % 0603"),
    ("22", R0603): ("C23345", "UNI-ROYAL(Uniroyal Elec)", "0603WAF220JT5E", "22 ohm 1 % 0603"),
    ("33", R0603): ("C23140", "UNI-ROYAL(Uniroyal Elec)", "0603WAF330JT5E", "33 ohm 1 % 0603"),
    ("33", R0402): ("C25105", "UNI-ROYAL(Uniroyal Elec)", "0402WGF330JTCE", "33 ohm 1 % 0402"),
    ("100", R0603): ("C22775", "UNI-ROYAL(Uniroyal Elec)", "0603WAF1000T5E", "100 ohm 1 % 0603"),
    ("220", R0603): ("C22962", "UNI-ROYAL(Uniroyal Elec)", "0603WAF2200T5E", "220 ohm 1 % 0603"),
    ("8.2k", R0603): ("C25981", "UNI-ROYAL(Uniroyal Elec)", "0603WAF8201T5E", "8.2 k 1 % 0603"),
    ("18k", R0603): ("C25810", "UNI-ROYAL(Uniroyal Elec)", "0603WAF1802T5E", "18 k 1 % 0603"),
    ("33k", R0603): ("C4216", "UNI-ROYAL(Uniroyal Elec)", "0603WAF3302T5E", "33 k 1 % 0603"),
    ("47k", R0603): ("C25819", "UNI-ROYAL(Uniroyal Elec)", "0603WAF4702T5E", "47 k 1 % 0603"),
    ("220k", R0603): ("C22961", "UNI-ROYAL(Uniroyal Elec)", "0603WAF2203T5E", "220 k 1 % 0603"),
    ("0", R0603): ("C21189", "UNI-ROYAL(Uniroyal Elec)", "0603WAF0000T5E", "0 ohm 0603"),
    # The overvoltage dividers of U1, 0.1 % thin film, both arms of one series (SCHEMATIC.md section 5).
    ("44.2k 0.1%", R0603): ("C861410", "YAGEO", "RT0603BRD0744K2L", "44.2 k 0.1 % 25 ppm 0603"),
    ("10k 0.1%", R0603): ("C95204", "YAGEO", "RT0603BRD0710KL", "10 k 0.1 % 25 ppm 0603"),
    # --- inductors and the crystal: the two of the core regulator and the clock are Raspberry Pi's choice
    ("3.3u AOTA-B201610S3R3-101-T", "L_Abracon_AOTA-B201610S"): ("C42411119", "Abracon LLC", "AOTA-B201610S3R3-101-T", "3.3 uH 2016"),
    ("10u SRN4018-100M", "L_Bourns-SRN4018"): ("C503307", "BOURNS", "SRN4018-100M", "10 uH 1.4 A 4 x 4 mm"),
    ("12MHz ABM8-272-T3", "Crystal_SMD_3225-4Pin_3.2x2.5mm"): ("C20625731", "Abracon LLC", "ABM8-272-T3", "12 MHz 10 pF 3225"),
    # --- connectors
    ("USB4125-GF-A-0190", "USB_C_Receptacle_GCT_USB4125-xx-x-0190_6P_TopMnt_Horizontal"):
        ("C5246813", "Global Connector Technology", "USB4125-GF-A-0190", "USB-C socket, 6 contacts"),
    ("USB4105-GF-A", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal"):
        ("C3020560", "Global Connector Technology", "USB4105-GF-A", "USB-C socket, 16 contacts"),
    ("FH34SRJ-10S-0.5SH(50)", "Hirose_FH34SRJ-10S-0.5SH_1x10-1MP_P0.50mm_Horizontal"):
        ("C324723", "HRS(Hirose)", "FH34SRJ-10S-0.5SH(50)", "FPC socket, 10 contacts, 0.5 mm"),
    # J6, through-hole, soldered by JLCPCB since 2026-11-30 (the user's decision; by hand before). JLCPCB
    # solders through-hole parts by wave. The part has two magnets, and its maker's drawing does not say
    # whether it may be wave-soldered; like parts of other makers may not (LAYOUT.md section 7). That is
    # asked of JLCPCB with the order. Connectors are outside the brand rule (DESIGN.md section 2).
    ("18061-S10022BC302R", "LXWCONN_18061-S10022BC302R_1x02_P2.80mm_Horizontal"):
        ("C55509467", "LXWCONN", "18061-S10022BC302R", "magnetic pogo connector, 2 contacts, through-hole"),
    # --- semiconductors: all inside the rule, brands as in DESIGN.md 3.5
    ("BAS16LT1G", "SOT-23"): ("C94377", "onsemi", "BAS16LT1G", "switching diode"),
    ("MBR0530T1G", "D_SOD-123"): ("C82046", "onsemi", "MBR0530T1G", "Schottky diode"),
    ("BZX84C12LT1G", "SOT-23"): ("C82475", "onsemi", "BZX84C12LT1G", "12 V Zener"),
    ("ESD9B5.0ST5G", "D_SOD-923"): ("C111566", "onsemi", "ESD9B5.0ST5G", "bidirectional TVS"),
    ("BSS138LT1G", "SOT-23"): ("C82045", "onsemi", "BSS138LT1G", "N-channel MOSFET"),
    ("MMBT3904LT1G", "SOT-23"): ("C81464", "onsemi", "MMBT3904LT1G", "NPN transistor"),
    ("TPS2121RUXR", "Texas_VQFN-HR-12_2x2.5mm_P0.5mm"): ("C485916", "Texas Instruments", "TPS2121RUXR", "power mux"),
    ("TLV76133DCYR", "SOT-223-3_TabPin2"): ("C7527500", "Texas Instruments", "TLV76133DCYR", "3.3 V regulator"),
    ("LP5907MFX-3.3/NOPB", "SOT-23-5"): ("C80670", "Texas Instruments", "LP5907MFX-3.3/NOPB", "3.3 V low-noise regulator"),
    ("TPS60150DRVR", "WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm"): ("C182429", "Texas Instruments", "TPS60150DRVR", "5 V charge pump"),
    ("TPD2E2U06DRLR", "SOT-553"): ("C1972959", "Texas Instruments", "TPD2E2U06DRLR", "USB ESD protection"),
    ("SN74LVC1G66DBVR", "SOT-23-5"): ("C133643", "Texas Instruments", "SN74LVC1G66DBVR", "analogue switch"),
    ("SN74LVC1G14DBVR", "SOT-23-5"): ("C7835", "Texas Instruments", "SN74LVC1G14DBVR", "Schmitt inverter"),
    ("RP2354A", "QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm_Vias1.2mm"): ("C41378174", "Raspberry Pi", "RP2354A", "MCU"),
    ("TPS61040DBVR", "SOT-23-5"): ("C7722", "Texas Instruments", "TPS61040DBVR", "boost converter"),
    ("TSV912IDT", "SOIC-8_3.9x4.9mm_P1.27mm"): ("C1509138", "STMicroelectronics", "TSV912IDT", "dual op-amp"),
    ("TLV3202AIDR", "SOIC-8_3.9x4.9mm_P1.27mm"): ("C129325", "Texas Instruments", "TLV3202AIDR", "dual comparator"),
    ("TLP2361(TPL,E", "Toshiba_SOIC-5-6_4.4x3.6mm_P1.27mm"): ("C107626", "TOSHIBA", "TLP2361(TPL,E", "optocoupler"),
}

# Parts that are on the board and that JLCPCB does not place: soldered by hand after the boards arrive. They
# are left out of the BOM and of the placement file on purpose, each for the reason given.
BY_HAND = {
    "J3": "debug header, fitted only on boards that are debugged",
    "J4": "debug header, fitted only on boards that are debugged",
    "SW1": "on the display side; only the component side is assembled. Omron B3FS-1000P, C271750 in JLCPCB's library",
    "SW2": "as SW1",
}

# Parts with two pads where it matters which is which. JLCPCB's footprint has the same two pads whichever
# way round its numbers go, so laying the pads over each other cannot tell: the name that JLCPCB's symbol
# gives its pin 1 must be one of these. Pad 1 of D2 is the cathode (net VHV; pad 2 is the switch node).
# D5 is bidirectional and is not here. L1 is below.
PAD_1_IS = {"C82046": ("K", "C", "CATHODE")}

# Parts whose pads JLCPCB numbers the other way round from the board: their pad number -> ours.
#
# L1, the inductor of the core regulator, has a white dot at one end, and Raspberry Pi's layout only works
# with the dot at the output capacitor ("Hardware design with RP2350", chapter 2: the wrong way round, the
# field of the inductor upsets the regulator). On the board pad 1 is the end with the dot, on +1V1, as in
# Raspberry Pi's own footprint. JLCPCB's footprint of this part is Abracon's top view: pad 1 left, pad 2
# right, the dot drawn top right, at pad 2 (a silkscreen circle at (0.90, -1.10) mm and one on the document
# layer at (1.00, -0.50) mm from the middle; read from EasyEDA on 2026-11-29, the datasheet is revision A
# of 2024-09-13). So their pad 2 goes on our pad 1. Their symbol has no pin names to check this by, and a
# small mark on their polarity layer sits at pad 1 as on every footprint: the reading rests on the drawn
# dot. It has to be looked at in JLCPCB's placement preview and written into the order remarks.
#
# J6, the pogo connector, lies with its body between its two solder pins and the board edge. On the board
# pad 1 is the west pin, beside the N magnet (contact 1 of LXWCONN's drawing). JLCPCB's footprint has its
# pad 1 on the other pin: drawn with the body above the pins, pad 1 is left, the letter S is on the left
# magnet and N on the right one (read from EasyEDA on 2026-11-30). Turned so that the body points at the
# board edge, their N is west like ours, and their pad 1 is the east pin. Laid pad number on pad number
# the connector would point into the board; so their pad 1 goes on our pad 2. export_fab.py also checks
# that the body of their footprint lies where the board's footprint has it.
THEIR_PAD_IS_OURS = {"C42411119": {"1": "2", "2": "1"}, "C55509467": {"1": "2", "2": "1"}}

# Two-pad parts that are neither a ceramic capacitor nor a resistor and that may go on either way round, each
# with the reason. export_fab.py stops at a two-pad part that is in none of the three tables above and
# here: a diode or a polarised capacitor added later must be thought about, not pass because its pads fit.
NO_DIRECTION = {
    "C111566": "ESD9B5.0ST5G is a bidirectional TVS",
    "C503307": "SRN4018 in the boost converter: no polarity mark, and the circuit does not care",
}

# Footprints that are no parts: copper, holes and marks.
NOT_A_PART = ("TP", "H", "TH", "FID")


def part(value, footprint):
    """The JLCPCB part for a value on a footprint, or None."""
    return PARTS.get((value, footprint))


def numbers():
    """Every C number in the table, once."""
    return sorted({p[0] for p in PARTS.values()}, key=lambda c: int(c[1:]))
