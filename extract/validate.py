"""Validate curriculum.json and print a summary table."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
cur = json.loads((Path(__file__).resolve().parent.parent / "curriculum.json").read_text(encoding="utf-8"))
errors = []
seen = {}
for sec in cur["sections"]:
    sec_req = 0
    print(f"\n{sec['name']} ({sec['credits']} หน่วยกิต)")
    for g in sec["groups"]:
        n = len(g["courses"])
        total = sum(c["credits"] for c in g["courses"])
        print(f"  - {g['name']}: {n} วิชา, รวม {total} หน่วยกิต, ต้องได้ {g['requiredCredits']} [{g['type']}]")
        if g["requiredCredits"] <= 0:
            errors.append(f"{g['id']}: requiredCredits must be > 0")
        if g["type"] == "required" and total != g["requiredCredits"]:
            errors.append(f"{g['id']}: required credits {total} != {g['requiredCredits']}")
        if g["type"] == "elective" and g["id"] != "free" and total < g["requiredCredits"]:
            errors.append(f"{g['id']}: not enough courses to reach requiredCredits")
        for c in g["courses"]:
            if c["code"] in seen:
                errors.append(f"duplicate {c['code']} in {g['id']} and {seen[c['code']]}")
            seen[c["code"]] = g["id"]
            if not c["name"] or not c["nameEn"]:
                errors.append(f"{c['code']}: missing name ({c['name']!r} / {c['nameEn']!r})")
            if c["credits"] not in (2, 3):
                errors.append(f"{c['code']}: unusual credits {c['credits']}")
        sec_req += g["requiredCredits"]
    if sec_req != sec["credits"]:
        errors.append(f"{sec['id']}: groups sum {sec_req} != {sec['credits']}")
core = [g for s in cur["sections"] for g in s["groups"] if g["id"].startswith("core-")]
n_core = sum(len(g["courses"]) for g in core)
print(f"\nวิชาบังคับกฎหมาย: {n_core} วิชา, {sum(g['requiredCredits'] for g in core)} หน่วยกิต (หลักสูตรระบุ 40 วิชา 92 หน่วยกิต)")
if n_core != 40:
    errors.append(f"core course count {n_core} != 40")
total = sum(s["credits"] for s in cur["sections"])
if total != cur["totalCredits"]:
    errors.append(f"sections sum {total} != totalCredits {cur['totalCredits']}")
print(f"รวมทั้งหลักสูตร: {total} หน่วยกิต, รายวิชาทั้งหมด {len(seen)} วิชา")
with open(Path(__file__).resolve().parent / "review.txt", "w", encoding="utf-8") as f:
    for sec in cur["sections"]:
        for g in sec["groups"]:
            for c in g["courses"]:
                f.write(f"{g['id']}|{c.get('sub', '')}|{'**' if c.get('star') else ''}{c['code']}|"
                        f"{c['credits']}|{c['name']}|{c['nameEn']}\n")
print("\nERRORS:" if errors else "\nOK: all checks passed")
for e in errors:
    print("  ", e)
sys.exit(1 if errors else 0)
