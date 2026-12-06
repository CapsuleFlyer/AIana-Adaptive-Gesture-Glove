#!/usr/bin/env python3
"""Draw the AIana glove circuit diagram (docs/wiring/circuit.png) with matplotlib.

Pins come from firmware/glove_esp32/glove_esp32.ino (FLEX_PINS, Wire.begin) and
docs/wiring/pinout.md. Each flex sensor is the upper leg of a voltage divider
(3V3 - flex - node - 10 kOhm - GND); the node goes to an ADC1 pin. If the breadboard is
wired the other way round, swap the two parts in `_divider` below.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "wiring" / "circuit.png"

EDGE = "#344054"
WIRE = "#475467"
POWER = "#B42318"
GROUND = "#1D2939"
FLEX = "#DCEBFA"
RESISTOR = "#FFF0CC"
BOARD = "#E9DDF7"
SENSOR = "#DDF2E3"

# (finger, serial channel, GPIO) in the order of FLEX_PINS in the firmware.
FLEX_CHANNELS = [
    ("Thumb", "flex1", 33),
    ("Index", "flex2", 32),
    ("Middle", "flex3", 34),
    ("Ring", "flex4", 35),
    ("Pinky", "flex5", 39),
]
RAIL_TOP, RAIL_BOTTOM = 58, 8


def _line(ax, xs, ys, color=WIRE, width=1.6):
    ax.plot(xs, ys, color=color, linewidth=width, solid_capstyle="round", zorder=1)


def _part(ax, x, y_low, y_high, text, color):
    ax.add_patch(Rectangle((x - 3.6, y_low), 7.2, y_high - y_low, facecolor=color,
                           edgecolor=EDGE, linewidth=1.4, zorder=3))
    ax.text(x, (y_low + y_high) / 2, text, ha="center", va="center", fontsize=9, zorder=4)


def _divider(ax, x, finger, channel, gpio):
    _line(ax, [x, x], [RAIL_TOP, 52])                 # 3V3 rail to flex sensor
    _part(ax, x, 40, 52, f"Flex\n{finger}", FLEX)
    _line(ax, [x, x], [40, 29])                       # flex sensor to the divider node
    ax.plot([x], [34.5], marker="o", color=EDGE, markersize=5, zorder=4)
    _part(ax, x, 17, 29, "10 kΩ", RESISTOR)
    _line(ax, [x, x], [17, RAIL_BOTTOM])              # resistor to the ground rail
    ax.text(x + 1.2, 35.8, f"to GPIO {gpio}\n({channel})", ha="left", va="bottom", fontsize=8,
            color=EDGE, zorder=4)


def _box(ax, x, y, w, h, color, title, lines, title_size=11):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                facecolor=color, edgecolor=EDGE, linewidth=1.6, zorder=2))
    ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=title_size,
            weight="bold", zorder=4)
    ax.text(x + 1.8, y + h - 7.4, "\n".join(lines), ha="left", va="top", fontsize=9.5,
            linespacing=1.55, zorder=4)


def make_circuit():
    fig, ax = plt.subplots(figsize=(13.5, 7.2))
    ax.set_xlim(0, 124)
    ax.set_ylim(-9, 66)
    ax.axis("off")

    xs = [9, 21, 33, 45, 57]
    _line(ax, [3, 62], [RAIL_TOP, RAIL_TOP], POWER, 2.4)
    _line(ax, [3, 62], [RAIL_BOTTOM, RAIL_BOTTOM], GROUND, 2.4)
    ax.text(2.5, RAIL_TOP + 1.6, "3V3", color=POWER, fontsize=10, weight="bold")
    ax.text(2.5, RAIL_BOTTOM - 3.4, "GND", color=GROUND, fontsize=10, weight="bold")
    for x, (finger, channel, gpio) in zip(xs, FLEX_CHANNELS):
        _divider(ax, x, finger, channel, gpio)
    ax.text(33, 63.2, "Five flex-sensor voltage dividers (one per finger)", ha="center",
            fontsize=11, weight="bold")

    _box(ax, 69, 10, 28, 49, BOARD, "ESP32 DevKit (WROOM-32)", [
        "ADC1 inputs, 12-bit (0 to 4095):",
        "  GPIO 33  ← flex1 (thumb)",
        "  GPIO 32  ← flex2 (index)",
        "  GPIO 34  ← flex3 (middle)",
        "  GPIO 35  ← flex4 (ring)",
        "  GPIO 39  ← flex5 (pinky)",
        "",
        "I2C (Wire.begin(25, 26)):",
        "  GPIO 25  = SDA",
        "  GPIO 26  = SCL",
        "",
        "3V3, GND to rails + MPU6050",
    ])

    _box(ax, 106, 30, 16, 24, SENSOR, "MPU6050", ["SDA", "SCL", "VCC", "GND", "AD0: open (0x68)"],
         title_size=11)
    for y, label, color in ((44.5, "SDA (G25)", WIRE), (40.5, "SCL (G26)", WIRE),
                            (36.5, "3V3", POWER), (33, "GND", GROUND)):
        _line(ax, [97.3, 105.8], [y, y], color, 1.8)
        ax.text(101.5, y + 0.6, label, ha="center", va="bottom", fontsize=7.5)

    ax.add_patch(FancyBboxPatch((69, -7), 28, 6, boxstyle="round,pad=0.3,rounding_size=1.2",
                                facecolor="#F1F3F5", edgecolor=EDGE, linewidth=1.6))
    ax.text(83, -4, "Laptop (Python app)", ha="center", va="center", fontsize=10.5, weight="bold")
    ax.annotate("", xy=(83, 9.6), xytext=(83, -0.8),
                arrowprops={"arrowstyle": "<|-|>", "color": WIRE, "linewidth": 1.8})
    ax.text(84.5, 4.3, "USB serial, 115200 baud, 50 Hz\n(CP2102 bridge)", ha="left", va="center",
            fontsize=9)

    ax.text(3, -4.5, "Voltage divider: 3V3 → flex sensor → node → 10 kΩ → GND.\n"
            "Bending raises the flex resistance, so the node voltage and ADC count fall.",
            ha="left", va="center", fontsize=9, color=EDGE)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=200, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    make_circuit()
