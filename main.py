"""THE WORLD IN ONE PAGE -- Friday 4 December 2026.

A program that draws one 1024x1024 newspaper front page summing up the
world news of Friday 4 December 2026 and writes it to /output/entry.png.

Pure standard library: the PNG bytes are encoded by hand (zlib + struct),
the letters come from a small 5x7 bitmap font drawn by this program, and
every story on the page is baked into the code below, so the run needs no
network and two runs write identical bytes.
"""

import math
import os
import struct
import zlib

WIDTH = 1024
HEIGHT = 1024

PAPER = (247, 243, 234)
INK = (18, 18, 18)
NAVY = (16, 36, 64)
RED = (176, 32, 32)
GREY = (112, 108, 100)
FAINT = (203, 197, 186)
CREAM = (238, 232, 218)
GOLD = (186, 138, 32)


class Canvas:
    """A plain RGB pixel buffer with tiny drawing primitives."""

    def __init__(self, width, height, colour):
        self.width = width
        self.height = height
        self.pixels = bytearray(colour * (width * height))

    def put(self, x, y, colour):
        if 0 <= x < self.width and 0 <= y < self.height:
            at = (y * self.width + x) * 3
            self.pixels[at:at + 3] = bytes(colour)

    def fill(self, x, y, w, h, colour):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        row = bytes(colour) * (x1 - x0)
        for yy in range(y0, y1):
            at = (yy * self.width + x0) * 3
            self.pixels[at:at + len(row)] = row

    def hline(self, x, y, w, colour, thick=1):
        self.fill(x, y, w, thick, colour)

    def vline(self, x, y, h, colour, thick=1):
        self.fill(x, y, thick, h, colour)

    def frame(self, x, y, w, h, colour, thick=1):
        self.hline(x, y, w, colour, thick)
        self.hline(x, y + h - thick, w, colour, thick)
        self.vline(x, y, h, colour, thick)
        self.vline(x + w - thick, y, h, colour, thick)

    def line(self, x0, y0, x1, y1, colour, thick=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.fill(x0, y0, thick, thick, colour)
            if x0 == x1 and y0 == y1:
                break
            step = 2 * err
            if step >= dy:
                err += dy
                x0 += sx
            if step <= dx:
                err += dx
                y0 += sy

    def disc(self, cx, cy, r, colour):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            span = int((r * r - dy * dy) ** 0.5)
            self.fill(cx - span, yy, span * 2 + 1, 1, colour)

    def ring(self, cx, cy, r, colour, thick=2):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            outer = int((r * r - dy * dy) ** 0.5)
            inner = int(max(0, (r - thick) * (r - thick) - dy * dy) ** 0.5)
            if dy * dy > (r - thick) * (r - thick):
                inner = -1
            if inner >= 0:
                self.fill(cx - outer, yy, outer - inner, 1, colour)
                self.fill(cx + inner + 1, yy, outer - inner, 1, colour)
            else:
                self.fill(cx - outer, yy, outer * 2 + 1, 1, colour)

    def triangle(self, x, y, w, h, colour):
        for row in range(h):
            span = int(w * (row + 1) / h / 2)
            self.fill(x + w // 2 - span, y + row, span * 2, 1, colour)


# A 5 wide by 7 tall bitmap font, drawn one letter at a time.
# Each glyph is seven rows of five cells; '#' is ink, '.' is empty.
GLYPHS = {
    "A": ("..#..", ".#.#.", "#...#", "#...#", "#####", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#..##", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
}

GLYPHS.update({
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#...#", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    ";": (".....", ".##..", ".##..", ".....", ".##..", ".##..", ".#..."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "/": ("....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."),
    "(": ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ")": (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    "%": ("##..#", "##.#.", "...#.", "..#..", ".#...", "#.#.#", "#..##"),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "&": (".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    '"': (".#.#.", ".#.#.", ".#.#.", ".....", ".....", ".....", "....."),
    "$": ("..#..", ".####", "#.#.#", ".###.", "..#.#", "####.", "..#.."),
    "[": (".###.", ".#...", ".#...", ".#...", ".#...", ".#...", ".###."),
    "]": ("###..", "...#.", "...#.", "...#.", "...#.", "...#.", "###.."),
    "_": (".....", ".....", ".....", ".....", ".....", ".....", "#####"),
})

CHAR_W = 6  # five ink columns plus one column of spacing
CHAR_H = 7


def text_width(text, scale):
    return len(text) * CHAR_W * scale - scale


def draw_text(canvas, text, x, y, scale, colour):
    """Draw upper-case text; unknown letters come out blank."""
    cx = x
    for ch in text.upper():
        glyph = GLYPHS.get(ch)
        if glyph is not None:
            for row, line in enumerate(glyph):
                for col, cell in enumerate(line):
                    if cell == "#":
                        canvas.fill(
                            cx + col * scale, y + row * scale,
                            scale, scale, colour,
                        )
        cx += CHAR_W * scale
    return cx


def draw_text_centred(canvas, text, cx, y, scale, colour):
    draw_text(canvas, text, cx - text_width(text, scale) // 2, y, scale, colour)


def wrap_text(text, max_width, scale):
    """Split text into lines that fit max_width pixels, word by word."""
    lines = []
    for paragraph in text.split("\n"):
        words = paragraph.split(" ")
        line = ""
        for word in words:
            trial = (line + " " + word).strip()
            if text_width(trial, scale) <= max_width:
                line = trial
            else:
                if line:
                    lines.append(line)
                line = word
        if line:
            lines.append(line)
    return lines


def draw_paragraph(canvas, text, x, y, max_width, scale, colour, leading=None):
    if leading is None:
        leading = CHAR_H * scale + 4 * scale // 2
    lines = wrap_text(text, max_width, scale)
    for line in lines:
        draw_text(canvas, line, x, y, scale, colour)
        y += leading
    return y


def png_chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(canvas, path):
    raw = bytearray()
    row_len = canvas.width * 3
    for y in range(canvas.height):
        raw.append(0)
        start = y * row_len
        raw += canvas.pixels[start:start + row_len]
    body = zlib.compress(bytes(raw), 9)
    header = struct.pack(">IIBBBBB", canvas.width, canvas.height, 8, 2, 0, 0, 0)
    blob = b"\x89PNG\r\n\x1a\n"
    blob += png_chunk(b"IHDR", header)
    blob += png_chunk(b"IDAT", body)
    blob += png_chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(blob)
    return len(blob)


def draw_icon(canvas, kind, x, y, size, colour):
    """A small pictogram drawn from the same primitives as the page."""
    if kind == "burst":
        cx = x + size // 2
        cy = y + size // 2
        canvas.disc(cx, cy, size // 5, colour)
        for step in range(8):
            angle = step * math.pi / 4
            ex = cx + int(0.45 * size * math.cos(angle))
            ey = cy + int(0.45 * size * math.sin(angle))
            sx = cx + int(0.22 * size * math.cos(angle))
            sy = cy + int(0.22 * size * math.sin(angle))
            canvas.line(sx, sy, ex, ey, colour, 3)
    elif kind == "warning":
        canvas.triangle(x + size // 8, y + size // 6, size * 3 // 4, size * 2 // 3, colour)
        draw_text(canvas, "!", x + size // 2 - 6, y + size // 3, 2, PAPER)
    elif kind == "boat":
        canvas.fill(x + size // 6, y + size * 2 // 3, size * 2 // 3, size // 8, colour)
        canvas.vline(x + size // 2, y + size // 5, size // 2, colour, 3)
        canvas.triangle(x + size // 2 + 3, y + size // 5, size // 3, size // 3, colour)
        for row in range(3):
            canvas.hline(x + size // 8 + row * 4, y + size * 7 // 8 + row * 3,
                         size * 3 // 4 - row * 8, colour, 2)
    elif kind == "bars":
        heights = (size * 3 // 4, size // 2, size // 4)
        for i, h in enumerate(heights):
            bx = x + size // 8 + i * size // 3
            canvas.fill(bx, y + size - h, size // 5, h, colour)
    elif kind == "globe":
        canvas.ring(x + size // 2, y + size // 2, size // 2 - 2, colour, 3)
        canvas.hline(x + 4, y + size // 2, size - 8, colour, 2)
        canvas.vline(x + size // 2, y + 4, size - 8, colour, 2)


LEAD = {
    "kicker": "RUSSIA - NUCLEAR",
    "headline": "BLAST KILLS 5 AT RUSSIA'S TOP NUCLEAR ARMS LAB",
    "deck": ("Five staff die in a fire at the Sarov nuclear weapons research "
             "centre, 400 km east of Moscow. Officials say no fissile "
             "material was present and radiation stayed normal."),
    "icon": "warning",
}

STORIES = [
    {
        "kicker": "EUROPE",
        "headline": "KYIV HIT BY BALLISTIC MISSILES",
        "deck": ("Russia strikes the Ukrainian capital on Friday evening as "
                 "Moscow summons British and French envoys over a fake "
                 "transcript of a Macron-Burnham call both capitals denounce."),
        "icon": "burst",
    },
    {
        "kicker": "MIDDLE EAST",
        "headline": "HOUTHI STRIKE KILLS SYRIA NAVY CHIEF",
        "deck": ("Iran-aligned Houthis hit a Saudi military base, killing "
                 "Syria's navy commander and three officers, as Tehran blames "
                 "Washington for disruption in the Gulf and Hormuz."),
        "icon": "boat",
    },
    {
        "kicker": "UNITED STATES",
        "headline": "US SHEDS 6,000 JOBS IN NOVEMBER",
        "deck": ("Hiring misses forecasts as Trump defends Nvidia chief Jensen "
                 "Huang and dismisses talk of impeachment over chip exports "
                 "to China."),
        "icon": "bars",
    },
    {
        "kicker": "ASIA - AMERICAS",
        "headline": "KIM IN BEIJING AS GONZALEZ RETURNS",
        "deck": ("Kim Jong-un makes a state visit to China while Venezuela's "
                 "Edmundo Gonzalez lands in Caracas after two years in exile."),
        "icon": "globe",
    },
]

TICKER = ("ALSO TODAY: HAITI RAID BREACHES GANG STRONGHOLD - PAPUA UNREST "
          "TOLL 62 - FRANCE RETURNS HUMAN ZOO REMAINS - EISENKOT NEARS "
          "ISRAEL GOVERNMENT - EU FREES 1.8 BN EURO FOR UKRAINE DEFENCE")

MARGIN = 36
INNER = WIDTH - 2 * MARGIN


def build_page():
    page = Canvas(WIDTH, HEIGHT, PAPER)

    # Masthead: a navy band with the paper's name and the day's date.
    page.fill(0, 0, WIDTH, 118, NAVY)
    draw_text_centred(page, "THE WORLD IN ONE PAGE", WIDTH // 2, 26, 5, PAPER)
    page.hline(MARGIN, 78, INNER, GOLD, 3)
    draw_text_centred(page, "FRIDAY - 4 DECEMBER 2026", WIDTH // 2, 88, 2, GOLD)
    page.hline(0, 118, WIDTH, INK, 4)

    # Lead story, full width, with a warning pictogram on the right.
    top = 140
    draw_text(page, LEAD["kicker"], MARGIN, top, 2, RED)
    headline_lines = wrap_text(LEAD["headline"], INNER - 230, 3)
    hy = top + 26
    for line in headline_lines:
        draw_text(page, line, MARGIN, hy, 3, INK)
        hy += 28
    draw_paragraph(page, LEAD["deck"], MARGIN, hy + 8, INNER - 230, 2, INK)
    icon_x = WIDTH - MARGIN - 190
    page.frame(icon_x, top + 10, 190, 190, FAINT, 2)
    draw_icon(page, LEAD["icon"], icon_x + 45, top + 55, 100, RED)
    draw_text_centred(page, "SAROV", icon_x + 95, top + 162, 2, GREY)
    page.hline(MARGIN, 400, INNER, INK, 3)

    # Four stories in a two by two grid.
    cell_w = (INNER - 20) // 2
    cell_h = 222
    for index, story in enumerate(STORIES):
        cx = MARGIN + (index % 2) * (cell_w + 20)
        cy = 420 + (index // 2) * (cell_h + 20)
        draw_text(page, story["kicker"], cx, cy, 2, RED)
        draw_icon(page, story["icon"], cx + cell_w - 58, cy - 4, 52, NAVY)
        head_lines = wrap_text(story["headline"], cell_w - 70, 3)
        hy = cy + 26
        for line in head_lines:
            draw_text(page, line, cx, hy, 3, INK)
            hy += 28
        draw_paragraph(page, story["deck"], cx, hy + 6, cell_w, 2, INK)
        if index % 2 == 0:
            page.vline(cx + cell_w + 10, cy, cell_h, FAINT, 2)

    # Ticker strip with the rest of the day's news, then the footer.
    strip_y = 898
    page.fill(0, strip_y, WIDTH, 66, NAVY)
    draw_paragraph(page, TICKER, MARGIN, strip_y + 10, INNER, 2, PAPER)
    page.hline(0, 978, WIDTH, INK, 2)
    draw_text_centred(
        page, "DRAWN BY CODE FROM THE DAY'S REPORTING - 4 DECEMBER 2026",
        WIDTH // 2, 990, 2, GREY,
    )
    return page


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    page = build_page()
    path = os.path.join(out_dir, "entry.png")
    size = write_png(page, path)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, WIDTH, HEIGHT))


if __name__ == "__main__":
    main()
