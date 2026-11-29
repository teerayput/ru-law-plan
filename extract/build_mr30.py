"""Parse มร.30 (20260904_mr30_269.pdf, ภาค 2/2569) into mr30.json and embed it into index.html.

Only courses in the law curriculum (curriculum.json) are kept.
Layout per page (word x positions): code + "(cr)" at x<40, "SEC." ~246, section no ~264,
day ~286, time ~294, room ~343/359, instructor ~397, exam "F 19 MAR. 2027 A" at x>=505.
"""
import json
import re
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
import fitz  # PyMuPDF

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PDF = ROOT / "20260904_mr30_269.pdf"
OUT = ROOT / "mr30.json"

CODE = re.compile(r"^[A-Z]{3}\d{4}$")
TIME = re.compile(r"^\d{4}-\d{4}$")
# "S" is Saturday and "SUN" Sunday in this PDF (13 MAR 2027 = Saturday is printed "S")
DAYS = {"M": "จ.", "TU": "อ.", "W": "พ.", "TH": "พฤ.", "F": "ศ.", "S": "ส.", "SA": "ส.", "SAT": "ส.", "SUN": "อา.", "SU": "อา."}
WEEKDAY = {"จ.": 0, "อ.": 1, "พ.": 2, "พฤ.": 3, "ศ.": 4, "ส.": 5, "อา.": 6}
WEEKDAY_ERRORS = []
MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def rows_of(page):
    rows = {}
    for x0, y0, x1, y1, w, *_ in page.get_text("words"):
        rows.setdefault(round(y0), []).append((x0, w))
    # merge rows whose y differs by <= 2 (exam date often sits 1pt lower than the code row)
    merged = []
    for y in sorted(rows):
        if merged and y - merged[-1][0] <= 2:
            merged[-1][1].extend(rows[y])
        else:
            merged.append([y, list(rows[y])])
    return [(y, sorted(ws)) for y, ws in merged]


def parse_exam(ws):
    t = [w for x, w in ws if x >= 505]
    for i in range(len(t) - 3):
        day, dd, mon, yy = t[i:i + 4]
        if day in DAYS and dd.isdigit() and mon.rstrip(".") in MONTHS and yy.isdigit():
            per = t[i + 4] if i + 4 < len(t) and re.fullmatch(r"[A-D]", t[i + 4]) else None
            iso = f"{int(yy):04d}-{MONTHS[mon.rstrip('.')]:02d}-{int(dd):02d}"
            import datetime
            if datetime.date.fromisoformat(iso).weekday() != WEEKDAY[DAYS[day]]:
                WEEKDAY_ERRORS.append(f"{iso} printed {day}")
            return iso, per
    return None, None


def parse_section(ws):
    t = [(x, w) for x, w in ws if 240 <= x < 395]
    words = [w for _, w in t]
    if "SEC." in words:
        rest = words[words.index("SEC.") + 1:]
        sec = {"section": rest[0] if rest and rest[0].isdigit() else ""}
    elif any(TIME.match(w) for w in words):  # single-section course: no "SEC." label
        rest = [""] + words
        sec = {"section": ""}
    else:
        return None
    day = next((w for w in rest[1:] if w in DAYS), None)
    time = next((w for w in rest if TIME.match(w)), None)
    room = [w for x, w in t if x >= 340]
    if day:
        sec["day"] = DAYS[day]
    if time:
        sec["time"] = f"{time[:2]}.{time[2:4]}-{time[5:7]}.{time[7:9]}"
    if room:
        sec["room"] = " ".join(room)
    return sec


def parse(keep):
    doc = fitz.open(PDF)
    courses = {}
    cur = None
    for page in doc:
        for y, ws in rows_of(page):
            first = ws[0][1] if ws else ""
            if ws and ws[0][0] < 40 and CODE.match(first):
                cr = next((w for x, w in ws if re.fullmatch(r"\(\d+\)", w)), None)
                cur = courses.setdefault(first, {"credits": int(cr[1:-1]) if cr else None, "sections": [], "exams": []})
            if cur is None:
                continue
            date, per = parse_exam(ws)
            if date and (date, per) not in cur["exams"]:
                cur["exams"].append((date, per))
            sec = parse_section(ws)
            if sec and sec not in cur["sections"]:
                cur["sections"].append(sec)
    out = {}
    for code, c in courses.items():
        if code not in keep:
            continue
        item = {"credits": c["credits"], "sections": c["sections"]}
        if c["exams"]:
            item["examDate"], item["examPeriod"] = c["exams"][0]
            if len(c["exams"]) > 1:
                item["otherExams"] = [{"examDate": d, "examPeriod": p} for d, p in c["exams"][1:]]
        out[code] = item
    return out, len(courses)


def embed(data):
    html_path = ROOT / "index.html"
    html = html_path.read_text(encoding="utf-8")
    start, end = "/* ==== MR30 START ==== */", "/* ==== MR30 END ==== */"
    a, b = html.index(start), html.index(end)
    block = f"{start}\nconst MR30 = {json.dumps(data, ensure_ascii=False, separators=(',', ':'))};\n"
    html_path.write_text(html[:a] + block + html[b:], encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cur = json.loads((ROOT / "curriculum.json").read_text(encoding="utf-8"))
    credits = {c["code"]: c["credits"] for s in cur["sections"] for g in s["groups"] for c in g["courses"]}
    courses, total = parse(set(credits))
    data = {"semester": "2/2569", "source": "มร.30 ภาค 2/2569 ส่วนกลาง (20260904_mr30_269.pdf)", "courses": courses}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    # checks
    errors = []
    for code, c in courses.items():
        if c["credits"] != credits[code]:
            errors.append(f"{code}: credits {c['credits']} != curriculum {credits[code]}")
        if "examDate" in c and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", c["examDate"]):
            errors.append(f"{code}: bad exam date")
    expected = {  # the user's own exam dates from e-Service
        "RAM1112": ("2027-03-21", "A"), "RAM1131": ("2027-03-09", "A"), "RAM1142": ("2027-03-19", "B"),
        "RAM1212": ("2027-03-16", "B"), "RAM1301": ("2027-03-10", "B"), "RAM1302": ("2027-03-18", "B"),
        "RAM1312": ("2027-03-20", "A"), "LAW1106": ("2027-03-19", "A"),
    }
    for code, (d, p) in expected.items():
        got = courses.get(code, {})
        ok = got.get("examDate") == d and got.get("examPeriod") == p
        print(f"  check {code}: มร.30 {got.get('examDate')} {got.get('examPeriod')}  e-Service {d} {p}  {'OK' if ok else 'MISMATCH'}")
        if not ok:
            errors.append(f"{code}: exam mismatch")
    print(f"exam weekday/date mismatches in whole PDF: {len(WEEKDAY_ERRORS)} {WEEKDAY_ERRORS[:5]}")
    law = [c for c in credits if c.startswith("LAW")]
    print(f"courses in PDF: {total}; kept (in curriculum): {len(courses)} / {len(credits)}"
          f"; LAW {sum(c in courses for c in law)}/{len(law)}; with sections {sum(bool(c['sections']) for c in courses.values())}"
          f"; multi-exam {sum('otherExams' in c for c in courses.values())}")
    missing_core = [c for g in (g for s in cur["sections"] for g in s["groups"] if g["id"].startswith("core-"))
                    for c in (x["code"] for x in g["courses"]) if c not in courses]
    print("core courses not offered this semester:", ", ".join(missing_core) or "-")
    embed(data)
    print("embedded into index.html")
    print("OK" if not errors else "ERRORS:\n  " + "\n  ".join(errors))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
