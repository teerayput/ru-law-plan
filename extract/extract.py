"""Extract text from the curriculum PDF into extract/<name>.txt (UTF-8).

The PDF font stores Thai tone marks / upper vowels as Private Use Area glyphs
(U+F700-U+F71A, the legacy Windows Thai positional forms). We map them back to
standard Unicode so words like "ด้าน", "แพ่ง", "ศาสตร์" come out correctly.

Note: the e-Services PDF may contain personal data and is intentionally excluded.
"""
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import fitz  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent

PUA_MAP = {
    0xF700: 0x0E10, 0xF701: 0x0E34, 0xF702: 0x0E35, 0xF703: 0x0E36,
    0xF704: 0x0E37, 0xF705: 0x0E48, 0xF706: 0x0E49, 0xF707: 0x0E4A,
    0xF708: 0x0E4B, 0xF709: 0x0E4C, 0xF70A: 0x0E48, 0xF70B: 0x0E49,
    0xF70C: 0x0E4A, 0xF70D: 0x0E4B, 0xF70E: 0x0E4C, 0xF70F: 0x0E0D,
    0xF710: 0x0E31, 0xF711: 0x0E4D, 0xF712: 0x0E47, 0xF713: 0x0E48,
    0xF714: 0x0E49, 0xF715: 0x0E4A, 0xF716: 0x0E4B, 0xF717: 0x0E4C,
    0xF718: 0x0E38, 0xF719: 0x0E39, 0xF71A: 0x0E3A,
}


def fix_thai(text: str) -> str:
    text = text.translate(PUA_MAP)
    # nikhahit + sara aa -> sara am ("ํา" -> "ำ"), also when a tone mark sits between
    text = text.replace("\u0E4D\u0E32", "\u0E33")
    for tone in "\u0E48\u0E49\u0E4A\u0E4B":
        text = text.replace("\u0E4D" + tone + "\u0E32", tone + "\u0E33")
    return text


def main(files):
    for name in files:
        doc = fitz.open(ROOT / name)
        parts = [f"===== PAGE {i} =====\n{fix_thai(page.get_text('text'))}"
                 for i, page in enumerate(doc, 1)]
        out = OUT / (Path(name).stem + ".txt")
        out.write_text("\n".join(parts), encoding="utf-8")
        print(f"{name}: {len(doc)} pages -> {out.name}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["04_69.pdf"])
