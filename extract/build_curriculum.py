"""Parse extract/04_69.txt (bachelor section, PDF pages 6-11) into curriculum.json.

Group metadata (names, credit requirements) comes from the curriculum structure
on PDF pages 5-6. Course membership is detected from the section headings.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "04_69.txt"
OUT = HERE.parent / "curriculum.json"

THAI = re.compile(r"[\u0E00-\u0E7F]")
CODE_LINE = re.compile(r"^\s*(\*\*)?((?:RAM|LAW)\d{4})\s*(.*)$")
CREDIT_LINE = re.compile(r"^\s*(\d)\s*$")

# (regex on a heading line) -> group id ; checked in order
HEADINGS = [
    (r"^\(1\) ภาษาไทย", "ge-thai"),
    (r"^\(2\) ภาษาอังกฤษ", "ge-eng"),
    (r"^\(3\) ภาษาและวัฒนธรรม", "ge-foreign"),
    (r"^1\.2 ด้านทักษะการใช้เทคโนโลยี", "ge-tech"),
    (r"^1\.3 ด้านทักษะการปรับตัว", "ge-adapt"),
    (r"^2\.1 ด้านทักษะการคิด", "ge-think"),
    (r"^2\.2 ด้านทักษะการเป็นผู้ประกอบการ", "ge-entre"),
    (r"^บังคับ 1 วิชา", "ge-citizen-req"),
    (r"^เลือก 1 วิชา$", "ge-citizen-el"),
    (r"^3\.2 ด้านการเห็นคุณค่า", "ge-art"),
    (r"^1\. กลุ่มวิชาหลักทั่วไปแห่งกฎหมาย", "core-1"),
    (r"^2\. กลุ่มวิชากฎหมายแพ่ง", "core-2"),
    (r"^3\. กลุ่มวิชากฎหมายอาญา", "core-3"),
    (r"^4\. กลุ่มวิชากฎหมายมหาชน", "core-4"),
    (r"^5\. กลุ่มวิชากฎหมายพาณิชย์", "core-5"),
    (r"^6\. กลุ่มวิชากฎหมายวิธีสบัญญัติ", "core-6"),
    (r"^7\. กลุ่มวิชากฎหมายระหว่างประเทศ", "core-7"),
    (r"^8\. กลุ่มวิชากฎหมายเกี่ยวกับ", "core-8"),
    (r"^กลุ่มวิชาเฉพาะด้าน", "law-elective"),
    (r"^หมวดวิชาเลือกเสรี", "STOP"),
]
ELECTIVE_SUB = re.compile(r"^([1-5])\.\s*(กฎหมาย.*)$")

from sections import SECTIONS, NOTES  # official headings + hierarchy
FREE_NOTE = ("เลือกวิชาใดก็ได้ที่เปิดสอนใน ม.ร. ที่ไม่ซ้ำกับวิชาศึกษาทั่วไปและวิชาเฉพาะ "
             "ยกเว้นวิชากฎหมายสำหรับนักศึกษาคณะอื่น")
FREE_EXCLUDED = ["LAW1104", "LAW1105", "LAW2114", "LAW2115", "LAW2116",
                 "LAW3113", "LAW3114", "LAW3115", "LAW3116"]


# Manual corrections: a bad Thai/English split and obvious typos in the source PDF.
OVERRIDES = {
    "LAW2109": {"name": "กฎหมายแพ่งและพาณิชย์ว่าด้วยยืม ฝากทรัพย์ เก็บของในคลังสินค้า ประนีประนอมยอมความ การพนันขันต่อ",
                "nameEn": "Civil and Commercial Code : Loan, Deposit, Warehousing, Compromise, Gambling and Betting"},
    "RAM1123": {"name": "ภาษาฮินดีและวัฒนธรรมอินเดีย"},
    "RAM1301": {"name": "คุณธรรมคู่ความรู้ (เดิม RAM1000)"},
    "LAW3171": {"name": "ศาลจำลอง 2"},
    "LAW4107": {"nameEn": "Philosophy of Law"},
    "LAW4102": {"name": "การว่าความและการจัดทำเอกสารทางกฎหมาย",
                "nameEn": "Lawyer Practice and Legal Document Preparation"},
    "LAW4165": {"name": "สังคมการเมืองสำหรับนักกฎหมาย"},
    "LAW4169": {"nameEn": "Problems in Intellectual Property Law"},
}


def split_name(raw_lines):
    """Split joined name lines into (thai, english)."""
    text = "\n".join(l.strip() for l in raw_lines if l.strip())
    last = max((i for i, ch in enumerate(text) if THAI.match(ch)), default=-1)
    if last < 0:
        return "", re.sub(r"\s+", " ", text).strip()
    nl = text.find("\n", last)
    if nl != -1:
        th, en = text[:nl], text[nl + 1:]
    else:
        # keep trailing number/punctuation tokens (e.g. "กฎหมายอาญา 1") in Thai part
        m = re.match(r"([\s\d\-\)\(]*?)(?=\s+[A-Za-z])", text[last + 1:])
        cut = last + 1 + (len(m.group(1)) if m else len(text) - last - 1)
        th, en = text[:cut], text[cut:]
    clean = lambda s: re.sub(r"\s+", " ", s).strip()
    return clean(th), clean(en)


def parse():
    text = SRC.read_text(encoding="utf-8")
    pages = re.split(r"===== PAGE (\d+) =====\n", text)
    page_text = {int(pages[i]): pages[i + 1] for i in range(1, len(pages), 2)}
    lines = []
    for p in range(6, 12):  # bachelor course lists
        lines += page_text[p].splitlines()[1:]  # drop running header

    group, sub = None, None
    courses = []  # dicts
    cur = None

    def finish(credits):
        nonlocal cur
        th, en = split_name(cur["raw"])
        courses.append({"group": cur["group"], "sub": cur["sub"], "code": cur["code"],
                        "name": th, "nameEn": en, "credits": credits, "star": cur["star"]})
        cur = None

    def next_is_credit(i):
        for nxt in lines[i + 1:]:
            if nxt.strip():
                return bool(CREDIT_LINE.match(nxt.strip()))
        return False

    for i, line in enumerate(lines):
        s = line.strip()
        if cur is not None:
            m = CREDIT_LINE.match(s)
            if m:
                finish(int(m.group(1)))
                continue
            # name line that ends with the credit ("... Procedure 3"), unless the
            # number is part of the name ("Criminal Law 1") and a credit line follows
            m = re.match(r"^(.*\S)\s+(\d)$", s)
            if (m and not next_is_credit(i) and not CODE_LINE.match(s)
                    and re.search(r"[A-Za-z]", m.group(1))):
                cur["raw"].append(m.group(1))
                finish(int(m.group(2)))
                continue
            cur["raw"].append(s)
            continue

        matched = False
        for pat, gid in HEADINGS:
            if re.match(pat, s):
                if gid == "STOP":
                    return courses
                group, sub, matched = gid, None, True
                break
        if matched:
            continue
        if group == "law-elective":
            m = ELECTIVE_SUB.match(s)
            if m:
                sub = f"{m.group(1)}. {m.group(2).strip()}"
                continue
        m = CODE_LINE.match(s)
        if m and group:
            rest = m.group(3).strip()
            cur = {"group": group, "sub": sub, "code": m.group(2),
                   "star": bool(m.group(1)), "raw": []}
            if rest:
                mm = re.match(r"^(.*\S)\s+(\d)$", rest)
                if mm:
                    cur["raw"].append(mm.group(1))
                    finish(int(mm.group(2)))
                else:
                    cur["raw"].append(rest)
    return courses


def build():
    courses = parse()
    by_group = {}
    for c in courses:
        by_group.setdefault(c["group"], []).append(c)
    sections = []
    for sec in SECTIONS:
        groups = []
        for gid, name, gtype, req, path in sec["groups"]:
            items = []
            for c in by_group.get(gid, []):
                item = {"code": c["code"], "name": c["name"], "nameEn": c["nameEn"],
                        "credits": c["credits"]}
                if c["sub"]:
                    item["sub"] = c["sub"]
                if c["star"]:
                    item["star"] = True
                item.update(OVERRIDES.get(c["code"], {}))
                items.append(item)
            if req is None:  # required group: must pass every course
                req = sum(i["credits"] for i in items)
            g = {"id": gid, "name": name, "path": path, "type": gtype,
                 "requiredCredits": req, "courses": items}
            if gid in NOTES:
                g["note"] = NOTES[gid]
            if gid == "free":
                g["excludedCodes"] = FREE_EXCLUDED
            groups.append(g)
        sections.append({"id": sec["id"], "name": sec["name"], "heading": sec["heading"],
                         "credits": sec["credits"], "groups": groups})
    cur = {
        "name": "หลักสูตรนิติศาสตรบัณฑิต (หลักสูตรปรับปรุง พ.ศ. 2565)",
        "faculty": "คณะนิติศาสตร์ มหาวิทยาลัยรามคำแหง",
        "source": "ระเบียบการสมัครเข้าเป็นนักศึกษา ม.ร. พ.ศ. 2569 (04_69.pdf) หน้า 67-73",
        "totalCredits": 140,
        "sections": sections,
    }
    OUT.write_text(json.dumps(cur, ensure_ascii=False, indent=1), encoding="utf-8")
    return cur


def embed(cur):
    """Replace the CURRICULUM block in index.html (between the marker comments)."""
    html_path = HERE.parent / "index.html"
    if not html_path.exists():
        return
    html = html_path.read_text(encoding="utf-8")
    start, end = "/* ==== CURRICULUM START ==== */", "/* ==== CURRICULUM END ==== */"
    a, b = html.index(start), html.index(end)
    block = f"{start}\nconst CURRICULUM = {json.dumps(cur, ensure_ascii=False, indent=1)};\n"
    html_path.write_text(html[:a] + block + html[b:], encoding="utf-8")
    print("embedded into", html_path)


if __name__ == "__main__":
    data = build()
    print("wrote", OUT)
    embed(data)
