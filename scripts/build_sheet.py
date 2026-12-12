"""Produce an A4 vector build sheet and a 1:1 textile placement template."""

from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.patches import Circle, Rectangle

OUT = Path(__file__).resolve().parents[1] / "hardware"
ink, text, line = "#132c40", "#41596c", "#c0cdd4"
red, blue, green = "#b24128", "#2367a0", "#007566"
fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4), facecolor="white")
ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 210), ylim=(297, 0))
ax.axis("off")


def label(x, y, s, size=9, c=ink, bold=False, align="left"):
    ax.text(
        x,
        y,
        s,
        ha=align,
        va="center",
        color=c,
        fontsize=size,
        weight="bold" if bold else "normal",
        family="DejaVu Sans",
    )


def wire(x1, y1, x2, y2, color=ink, width=1.1, style="-"):
    ax.plot([x1, x2], [y1, y2], color=color, lw=width, ls=style, solid_capstyle="round")


def box(x, y, w, h, bg="white", ec=ink, style="-"):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=bg, edgecolor=ec, lw=1, ls=style))


def dot(x, y, c, r=0.8):
    ax.add_patch(Circle((x, y), r, color=c, zorder=3))


def tag(x, y, s, c):
    label(x, y, s, 8, c, True, "center")


label(14, 14, "DISCREET COMMS     /     PROTOTYPE  01", 8, green, True)
label(196, 14, "A4    •    100% SCALE", 8, text, True, "right")
label(14, 25, "Three-site vibration sleeve", 19, ink, True)
label(
    14,
    34,
    "The EMG armband communicates over BLE only. All wires below belong to the sleeve.",
    9,
    text,
)
wire(14, 40, 196, 40, line)
label(14, 47, "01    Motor power", 11, ink, True)
label(196, 47, "Matching net labels connect throughout.", 8, text, False, "right")
box(14, 56, 32, 20, "#f4f8f9")
tag(30, 62, "B1   /   1578", ink)
label(30, 70, "500 mAh LiPo", 8, text, False, "center")
wire(46, 66, 65, 66)
label(55.5, 62, "JST-PH", 7, text, False, "center")
box(65, 54, 41, 25, "#f4f8f9")
tag(85.5, 60, "U1   /   4062", ink)
label(85.5, 67, "Feather nRF52840", 8, text, False, "center")
label(85.5, 73, "Express", 8, text, False, "center")
wire(106, 60, 153, 60, red)
tag(114, 56, "3V", red)
wire(106, 74, 142, 74, ink)
tag(114, 70, "GND", ink)
wire(128, 60, 128, 66, red)
dot(128, 60, red)
wire(125, 66, 131, 66, ink)
wire(125, 68, 131, 68, ink)
wire(128, 68, 128, 74)
dot(128, 74, ink)
tag(124, 63, "+", red)
label(133, 67, "C1   100 µF", 7, ink)
dot(153, 60, red)
dot(166, 60, red)
wire(153, 60, 164, 55, red)
wire(166, 60, 187, 60, red)
tag(185, 56, "VM", red)
tag(160, 66, "S1", ink)
label(160, 72, "Motor cutoff", 8, text, False, "center")
label(
    14,
    86,
    "Run VM and GND to all three drivers. S1 opens the motor rail. C1 stays on the Feather side.",
    9,
    text,
)
wire(14, 93, 196, 93, line)
label(14, 101, "02    One driver per site", 11, ink, True)
label(196, 101, "U2–U4   /   Adafruit 5648", 8, text, False, "right")
for i, y in enumerate((119, 147, 175), 1):
    tag(22, y, f"U1.D{i + 8}", green)
    wire(31, y, 80, y, green)
    dot(46, y, green)
    wire(46, y, 46, y + 7, green)
    wire(46, y + 7, 49, y + 7)
    box(49, y + 5, 12, 4)
    wire(61, y + 7, 64, y + 7)
    label(65, y + 7, "GND", 7, ink, True)
    label(55, y + 11, f"R{i}  47 kΩ", 6.5, text, False, "center")
    box(80, y - 10, 44, 20, "#f4f8f9")
    label(83, y - 6, "V+", 7, red, True)
    label(83, y, "In", 7, green, True)
    label(83, y + 6, "GND", 7, ink, True)
    tag(102, y, f"U{i + 1}", ink)
    tag(120, y - 4, "+", red)
    tag(120, y + 4, "−", blue)
    wire(70, y - 6, 80, y - 6, red)
    tag(66, y - 6, "VM", red)
    wire(80, y + 6, 76, y + 6)
    wire(76, y + 6, 76, y + 12)
    tag(76, y + 14, "GND", ink)
    wire(124, y - 4, 161, y - 4, red)
    wire(124, y + 4, 161, y + 4, blue)
    label(135, y - 7, "red", 7, red)
    label(135, y + 1, "blue", 7, blue)
    ax.add_patch(Circle((168, y), 8, facecolor="white", edgecolor=ink, lw=1))
    tag(168, y, f"M{i}", ink)
    label(196, y, f"Site {i}", 8, ink, True, "right")
wire(14, 195, 196, 195, line)
label(14, 203, "03    Pocket positions", 11, ink, True)
label(196, 203, "60 mm pitch    /    Ø 10 mm discs", 8, text, False, "right")
label(
    14,
    211,
    "Transfer the centres to a flexible sleeve. Route each pair out through the open end of its pocket.",
    8.5,
    text,
)
box(25, 218, 160, 36, "white", text, "--")
for i, x in enumerate((45, 105, 165), 1):
    y = 236
    for sign in (-1, 1):
        wire(x + sign * 8, y - 9, x + sign * 8, y + 9, green, 0.9, "--")
    wire(x - 8, y + 9, x + 8, y + 9, green, 0.9, "--")
    ax.add_patch(Circle((x, y), 5, facecolor="white", edgecolor=ink, lw=0.8))
    wire(x - 3, y, x + 3, y, ink, 0.6)
    wire(x, y - 3, x, y + 3, ink, 0.6)
    label(x, y - 13, f"M{i}", 8, ink, True, "center")
    label(
        x, y + 14, ("Wrist end", "Middle", "Elbow end")[i - 1], 7, text, False, "center"
    )
wire(25, 264, 75, 264)
for x in range(25, 76, 5):
    wire(x, 264, x, 261 if x % 10 == 5 else 262, ink, 0.7)
label(50, 269, "50 mm scale check", 8, text, False, "center")
label(88, 262, "Print at actual size. Check the ruler before cutting.", 8.5, ink, True)
label(88, 269, "Keep solder joints and the battery off the skin.", 8.5, text)
wire(14, 277, 196, 277, line)
label(
    14,
    283,
    "Bench prototype    /    Verify unloaded first. See docs/BUILD.md for the test sequence.",
    8,
    text,
)
fig.savefig(OUT / "schematics/sleeve.pdf", metadata={"CreationDate": None})
fig.savefig(OUT / "schematics/sleeve.png", dpi=120)
