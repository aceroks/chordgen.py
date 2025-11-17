#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os, re

# ---------------- PDF (optional) ----------------
HAVE_PDF = False
try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    HAVE_PDF = True
except Exception:
    HAVE_PDF = False

# ===== FONT SETTINGS =====
# Change this ONE number if you want bigger/smaller:
FONT_SIZE = 16                 # try 14 if 16 is too big
LINE_SPACING = FONT_SIZE + 4   # vertical spacing between lines

PRIMARY_FONT = "CascadiaCode"
PRIMARY_BOLD = "CascadiaCodeBold"
FALLBACK_FONT = "Courier"
FALLBACK_BOLD = "Courier-Bold"


def try_register_fonts():
    """
    Try to register CascadiaCode regular + bold.
    Returns (regular_font_name, bold_font_name).
    Falls back to built-in Courier / Courier-Bold.
    """
    if not HAVE_PDF:
        return FALLBACK_FONT, FALLBACK_BOLD

    regular_name = FALLBACK_FONT
    bold_name = FALLBACK_BOLD

    regular_paths = [
        "/Library/Fonts/CascadiaCode.ttf",
        "/Library/Fonts/CascadiaCode-Regular.ttf",
        os.path.expanduser("~/Library/Fonts/CascadiaCode.ttf"),
        os.path.expanduser("~/Library/Fonts/CascadiaCode-Regular.ttf"),
        "/usr/share/fonts/truetype/cascadia/CascadiaCode.ttf",
        "/usr/share/fonts/truetype/CascadiaCode.ttf",
    ]
    bold_paths = [
        "/Library/Fonts/CascadiaCodeBold.ttf",
        "/Library/Fonts/CascadiaCode-Bold.ttf",
        os.path.expanduser("~/Library/Fonts/CascadiaCodeBold.ttf"),
        os.path.expanduser("~/Library/Fonts/CascadiaCode-Bold.ttf"),
        "/usr/share/fonts/truetype/cascadia/CascadiaCodeBold.ttf",
        "/usr/share/fonts/truetype/cascadia/CascadiaCode-Bold.ttf",
        "/usr/share/fonts/truetype/CascadiaCodeBold.ttf",
        "/usr/share/fonts/truetype/CascadiaCode-Bold.ttf",
    ]

    # Try regular Cascadia
    for p in regular_paths:
        if os.path.exists(p):
            try:
                pdfmetrics.registerFont(TTFont(PRIMARY_FONT, p))
                regular_name = PRIMARY_FONT
                break
            except Exception:
                pass

    # Try bold Cascadia
    for p in bold_paths:
        if os.path.exists(p):
            try:
                pdfmetrics.registerFont(TTFont(PRIMARY_BOLD, p))
                bold_name = PRIMARY_BOLD
                break
            except Exception:
                pass

    return regular_name, bold_name


# ---------------- Utilities ----------------
def safe_title(s):
    s = s or "chart"
    return re.sub(r"[^A-Za-z0-9_\-]+","_",s).strip("_") or "chart"

CTRL = re.compile(r'[\x00-\x1F\x7F\u200B-\u200D\uFEFF]')
def clean(s):
    return CTRL.sub("", (s or "").replace("\x00",""))


# ---------------- Undo ----------------
def parse_undo(s):
    t = (s or "").strip().lower()
    if t == "u":
        return ("u",1)
    if t.startswith("us"):
        n = t[2:]
        if n == "" or n.isdigit():
            return ("us", int(n or "1"))
    return (None,0)

def undo_line(sections, current=None):
    if current is not None and current:
        current.pop()
        print("Undid line.")
        return True
    if sections and sections[-1]["content"]:
        sections[-1]["content"].pop()
        print("Undid line in last section.")
        return True
    print("Nothing to undo.")
    return False

def undo_sections(sections, n):
    if not sections:
        print("No sections to undo.")
        return False
    n = max(1, min(n, len(sections)))
    for _ in range(n):
        sections.pop()
    print(f"Undid {n} section(s).")
    return True


# ---------------- Lyrics: bracket parsing ----------------
def parse_brackets(line: str):
    out = []
    places = []
    i = 0
    while i < len(line):
        if line[i] == "[":
            j = line.find("]", i+1)
            if j != -1:
                chord = line[i+1:j].strip()
                col = len(out)
                # end-of-line chord: place above the space after the last word
                if j == len(line) - 1:
                    if not out or out[-1] != " ":
                        out.append(" ")
                        col = len(out) - 1
                places.append((col, chord))
                i = j + 1
                continue
        out.append(line[i])
        i += 1
    plain = "".join(out)
    return plain, places

def align_chords(plain: str, places):
    width = len(plain)
    for col, ch in places:
        width = max(width, col + len(ch))
    chord_row = [" "] * width
    lyric_row = list(plain.ljust(width))
    for col, ch in places:
        for k, c in enumerate(ch):
            idx = col + k
            if idx >= len(chord_row):
                grow = idx + 1 - len(chord_row)
                chord_row.extend([" "] * grow)
                lyric_row.extend([" "] * grow)
            chord_row[idx] = c
    return "".join(chord_row).rstrip(), "".join(lyric_row).rstrip()


# ---------------- Instrumental bars ----------------
NOTATION = ("||:",":||","|:|","1.","2.","D.S.","D.C.","Coda","Fine","VAMP","N.C.")
def normalize_bar_line(text: str):
    if any(tok in text for tok in NOTATION):
        return [text]
    compact = re.sub(r"\s+","", text)
    if not compact:
        return [text]
    parts = [p for p in compact.split("|") if p]
    bars = []
    for p in parts:
        m = re.match(r"([A-G][#b]?(?:maj7|m7|m|sus2|sus4|add9|dim|aug|7)?)([/]*)", p)
        if not m:
            return [text]
        chord = m.group(1)
        bars.append(f"|{chord} / / /|")
    return ["".join(bars).replace("||","|")]


# ---------------- Preview layout (terminal only) ----------------
def layout_section(sec):
    out = [sec["name"], ""]
    if sec["kind"] == "l":
        for raw in sec["content"]:
            plain, places = parse_brackets(raw)
            chord, lyric = align_chords(plain, places)
            if chord.strip():
                out.append(chord)
            out.append(lyric)
    else:
        for raw in sec["content"]:
            for ln in normalize_bar_line(raw):
                out.append(ln)
    out.append("")
    return out

def build_preview(sections):
    lines = []
    for s in sections:
        lines.extend(layout_section(s))
    while lines and lines[-1].strip()=="":
        lines.pop()
    return lines


# ---------------- PDF writer (with smart pagination) ----------------
def write_pdf(title, key, sections, out_path):
    """
    Writes a PDF where:
      - Section titles are always tied to the first line of their section.
      - For lyrics, chord line + lyric line are kept together.
      - For the SECTION as a whole, a single blank line after the section
        is included and kept with the end of that section.
    """
    if not HAVE_PDF:
        print("PDF not available (ReportLab not installed).")
        return

    regular_font, bold_font = try_register_fonts()

    c = canvas.Canvas(out_path, pagesize=letter)
    w, h = letter
    margin = 54
    lh = LINE_SPACING

    # ---- Title & key at top of first page ----
    y = h - margin
    c.setFillColorRGB(0, 0, 0)
    c.setFont(bold_font, FONT_SIZE)

    keytxt = f"Key: {key}" if key else ""
    c.drawString(margin, y, title)
    if keytxt:
        kw = c.stringWidth(keytxt, bold_font, FONT_SIZE)
        c.drawString(w - margin - kw, y, keytxt)

    # extra space after title
    y -= lh * 2

    # Build chunks: each chunk is a list of lines that must stay together.
    chunks = []

    for sec in sections:
        name = sec["name"]
        kind = sec["kind"]
        content = sec["content"]

        if not content:
            # Empty section: just header + blank
            chunks.append([name, ""])
            continue

        first_content = True
        section_chunks = []

        if kind == "l":
            # Lyrics: chord+lyric pairs where chords exist
            for raw in content:
                plain, places = parse_brackets(raw)
                chord_line, lyric_line = align_chords(plain, places)

                if first_content:
                    block = [name, ""]  # header + blank before section content
                    if chord_line.strip():
                        block.append(chord_line)
                        block.append(lyric_line)
                    else:
                        block.append(lyric_line)
                    section_chunks.append(block)
                    first_content = False
                else:
                    block = []
                    if chord_line.strip():
                        block.append(chord_line)
                        block.append(lyric_line)
                    else:
                        block.append(lyric_line)
                    section_chunks.append(block)
        else:
            # Instrumental: bar lines
            for raw in content:
                for ln in normalize_bar_line(raw):
                    if first_content:
                        block = [name, "", ln]  # header + blank + first bar line
                        section_chunks.append(block)
                        first_content = False
                    else:
                        section_chunks.append([ln])

        # Add one blank line after the section,
        # tied to the last chunk (Option 1 from your choice).
        if section_chunks:
            section_chunks[-1].append("")

        # Append section's chunks to global list
        chunks.extend(section_chunks)

    # ---- Now paginate chunks ----
    for block in chunks:
        needed = len(block) * lh
        if y - needed < margin:
            # Need new page
            c.showPage()
            c.setFillColorRGB(0, 0, 0)
            c.setFont(bold_font, FONT_SIZE)
            y = h - margin

        for ln in block:
            c.drawString(margin, y, ln)
            y -= lh

    c.showPage()
    c.save()


# ---------------- Input helpers ----------------
def read_block(label, sections):
    print(label)
    print("(end with . on its own line)")
    buf = []
    while True:
        s = clean(input())
        cmd, n = parse_undo(s)
        if cmd == "u":
            undo_line(sections, buf)
            continue
        if cmd == "us":
            undo_sections(sections, n)
            return None
        if s.strip() == ".":
            return buf
        buf.append(s.rstrip("\n"))

def menu():
    print("1) New section")
    print("2) Preview")
    print("3) Undo section")
    print("4) Finish")
    return input("> ").strip()


# ---------------- Main app ----------------
def main():
    print("Chord Chart Engine")
    title = input("Song title: ").strip()
    key = input("Key: ").strip()
    sections = []

    while True:
        name = clean(input("Section name: ").strip())
        kind = clean(input("Lyric or Instrumental: ").lower().strip())
        kind = "l" if kind.startswith("l") else "i"

        if kind == "l":
            lines = read_block("Lyrics:", sections)
            if lines is None:  # undo sections was used
                continue
            sections.append({"name": name, "kind": "l", "content": lines})
        else:
            mode = clean(input("Repeat or Manual: ").lower().strip())
            mode = "r" if mode.startswith("r") else "m"
            if mode == "r":
                chords = clean(input("Chords: "))
                reps = int(clean(input("Repeats: ")) or "1")
                toks = [t for t in chords.split() if t]
                pattern = "".join(f"|{t} / / /|" for t in toks).replace("||", "|")
                sections.append({"name": name, "kind": "i", "content": [f"{pattern} {reps}x"]})
            else:
                lines = read_block("Manual:", sections)
                if lines is None:
                    continue
                if clean(input("Repeat this? (y/n): ").lower()).startswith("y"):
                    reps = int(clean(input("Repeats: ")) or "1")
                    norm = []
                    for raw in lines:
                        norm.extend(normalize_bar_line(raw))
                    patt = "".join(norm).replace("||","|")
                    sections.append({"name": name, "kind": "i", "content": [f"{patt} {reps}x"]})
                else:
                    sections.append({"name": name, "kind": "i", "content": lines})

        # ---- ALWAYS show the 4-choice menu after each section ----
        while True:
            choice = menu()
            if choice == "1":
                break  # back to top: add new section
            elif choice == "2":
                lines = build_preview(sections)
                print("\nPREVIEW\n" + title)
                for ln in lines:
                    print(ln)
            elif choice == "3":
                undo_sections(sections, 1)
            elif choice == "4":
                lines = build_preview(sections)
                print("\nFINAL\n" + title)
                for ln in lines:
                    print(ln)
                if input("\nPDF? (y/n): ").lower().startswith("y"):
                    folder = "/storage/emulated/0/Documents/ChordCharts"
                    os.makedirs(folder, exist_ok=True)
                    out = os.path.join(folder, safe_title(title) + ".pdf")
                    write_pdf(title, key, sections, out)
                    print("Saved:", out)
                return
            else:
                print("Choose 1, 2, 3, or 4.")

if __name__ == "__main__":
    main()
