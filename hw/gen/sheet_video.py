"""Sheet 6 video: HDMI, microSD, audio. HDMI and SD follow the Tang Nano 20K schematic (sheets DISPLAY and PERIPHERALS).

The Tang Nano connects HPD, CEC and DDC to FPGA pins that carry the Z80 bus and the mouse here (25, 26, 52, 53); they stay open.
"""
from blocks import C, R, RN, flag, chosen


def draw(b):
    pairs = ["D2", "D1", "D0", "CK"]
    h = {}
    for p in pairs:
        for v in "PN":
            C(b, "C0402 100n 16V", f"T_{p}_{v}", f"H_{p}_{v}", group="hdmi")
            R(b, "R0402 499R", f"H_{p}_{v}", "GND", group="hdmir")
            h[f"{p}{'+' if v == 'P' else '-'}"] = f"H_{p}_{v}"
    for x, y in (("D2", "D1"), ("D0", "CK")):
        chosen(b, "esd_hdmi", "TPD4E05U06DQAR", {"1": f"H_{x}_P", "10": f"H_{x}_P", "2": f"H_{x}_N", "9": f"H_{x}_N", "4": f"H_{y}_P", "7": f"H_{y}_P",
                 "5": f"H_{y}_N", "6": f"H_{y}_N", "3": "GND", "8": "GND"}, group="hdmib")
    chosen(b, "hdmi", "HDMI-019S", {**h, "D2S": "GND", "D1S": "GND", "D0S": "GND", "CKS": "GND", "CEC": "NC", "UTILITY": "NC", "SCL": "NC", "SDA": "NC", "GND": "GND",
             "+5V": "HDMI_5V", "HPD": "NC", "SH": "GND"}, group="hdmib")
    chosen(b, "schottky", "B5819W", {"K": "HDMI_5V", "A": "+5V_USB"}, group="hdmib")
    C(b, "C0603 100n 50V", "HDMI_5V", "GND", group="hdmib")
    flag(b, "HDMI_5V")

    chosen(b, "microsd", "TF-01A", {"DAT2": "SD_D2", "DAT3/CD": "SD_CS_N", "CMD": "SD_CMD", "VDD": "+3V3", "CLK": "SD_CLK", "VSS": "GND", "DAT0": "SD_D0",
             "DAT1": "SD_D1", "DET": "NC", "SHIELD": "GND"}, group="sd")
    R(b, "R0603 22R", "SD_CLK_R", "SD_CLK", group="sd")
    RN(b, "rn10k", ["SD_D2", "SD_CS_N", "SD_CMD", "SD_D0"], "+3V3", group="sd")
    R(b, "R0603 10k", "SD_D1", "+3V3", group="sd")
    C(b, "C0603 4u7 16V", "+3V3", "GND", group="sd")
    C(b, "C0603 100n 50V", "+3V3", "GND", group="sd")

    # PWM → low-pass 3k3/4n7 (10.3 kHz) → divider 22k/10k (trimmer) → amplifier, input 10 kΩ, 23.5 dB (PAM8302A datasheet p. 2/3)
    R(b, "R0603 3k3", "PWM", "AUDIO", group="audio")
    C(b, "C0603 4n7 50V", "AUDIO", "GND", group="audio")
    R(b, "R0603 22k", "AUDIO", "AUDIO_P", group="audio")
    chosen(b, "trimpot", "10k volume", {"1": "GND", "2": "AUDIO_W", "3": "AUDIO_P"}, group="audio")
    C(b, "C0603 1u 50V", "AUDIO_W", "AMP_INP", group="audio")
    C(b, "C0603 1u 50V", "GND", "AMP_INN", group="audio")
    chosen(b, "amplifier", "PAM8302AASCR", {"~{SD}": "AMP_SD_N", "NC": "NC", "IN+": "AMP_INP", "IN-": "AMP_INN", "OUT+": "SPK_P", "OUT-": "SPK_N", "VDD": "+5V",
             "GND": "GND"}, group="audio2")
    R(b, "R0603 100k", "AMP_SD_N", "+5V", group="audio2")
    C(b, "C0603 1u 50V", "AMP_SD_N", "GND", group="audio2")       # enables the amplifier about 0.1 s after power-up, which avoids a loud click
    C(b, "C0603 10u 10V", "+5V", "GND", group="audio2")
    C(b, "C0603 1u 50V", "+5V", "GND", group="audio2")
    chosen(b, "speaker", "Speaker 4-8 Ω", {"1": "SPK_P", "2": "SPK_N", "MP": "GND"}, group="audio2")
    C(b, "C0603 10u 10V", "AUDIO", "LINE_C", group="audio2")
    R(b, "R0603 1k", "LINE_C", "LINE", group="audio2")
    R(b, "R0603 100k", "LINE", "GND", group="audio2")
    chosen(b, "audio_jack", "PJ-320A", {"T": "LINE", "R1": "LINE", "R2": "GND", "S": "GND"}, group="audio2")
    b.note("HDMI: its 5 V come from behind the 0.5 A fuse of the keyboard. 100 nF capacitors and 499 Ω to ground as on the Tang Nano 20K.\n"
            "Audio jack: mono line output for active speakers, not for headphones.\n"
            "SD: D1 and D2 are on 85 and 80 as on the Tang Nano; avg67's second SD port is therefore not available.")
