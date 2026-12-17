"""Tests for official.inspection_record: a place shows the county's own result of its latest visit, routine or re-inspection, with
that visit's date and kind, and the counts beside it are of routine visits alone (16 Dec 2026).
Run: ../.venv/bin/python test_inspections.py   (exits 1 on any failure)

The visits are real ones from Public Health Madison & Dane County's sheet, but for the licenses that begin with "made-up" and the
inspection numbers of The Globe's visits (1 to 3 are stand-ins).
"""
import sys

import pandas as pd

from official import inspection_record

NO, YES, SHUT = "No Reinspection Required", "Reinspection Required", "Immediate Suspension"
AGAIN = "First Reinspection Chargeable"
VISITS = [  # license, number, type, time, result
    # The Globe: suspended, and passed the next day
    ("LICFDD-2018-00698", 1, "Routine Inspection", "2024-10-23 14:50:00", YES),
    ("LICFDD-2018-00698", 2, "Routine Inspection", "2026-06-29 17:08:27", SHUT),
    ("LICFDD-2018-00698", 3, AGAIN, "2026-06-30 13:56:19", NO),
    # both visits on one day, and the re-inspection carries the later number but the earlier time
    ("LICFDD-2020-00045", 3682465, "Routine Inspection", "2025-10-16 17:08:25", YES),
    ("LICFDD-2020-00045", 3682466, AGAIN, "2025-10-16 16:40:00", NO),
    # sent back, and sent back again at the re-inspection
    ("made-up-1", 10, "Routine Inspection", "2026-03-02 10:00:00", YES),
    ("made-up-1", 11, "Reinspection Non-Chargeable", "2026-03-09 10:00:00", YES),
    # what comes after the routine visit is no result: a cancelled re-inspection, a pre-inspection
    ("made-up-2", 20, "Routine Inspection", "2026-03-02 10:00:00", YES),
    ("made-up-2", 21, "Subsequent Reinspection Chargeable", "2026-03-09 10:00:00", "Cancelled"),
    ("made-up-2", 22, "Pre-Inspection", "2026-04-01 10:00:00", NO),
    # no routine visit since 2023: no record, as before
    ("made-up-3", 30, "Routine Inspection", "2022-12-20 10:00:00", YES),
    ("made-up-3", 31, "Re-Inspection Chargeable", "2023-01-05 10:00:00", NO),
]
SHEET = pd.DataFrame([{"lic": "PHMDC-" + lic, "InspectionNbr": str(nbr), "InspectionType": kind, "d": pd.Timestamp(time), "InspecResultStatus": result,
                       "InspecResultType": "DENIED" if result in (YES, SHUT) else "APPROVED"} for lic, nbr, kind, time, result in VISITS])
# one violation at each of The Globe's visits, the re-inspection's among them
ITEMS = pd.DataFrame([{"InspectionNbr": n, "GUIDE_TYPE": "IONN 2017", "GUIDE_ITEM_TEXT": "", "RepeatViolation": ""} for n in ("1", "2", "3")])

fails, n = [], 0


def check(label, got, want):
    global n
    n += 1
    if got != want:
        fails.append(f"{label}: got {got!r}, want {want!r}")


def stops(sheet):
    try:
        inspection_record(sheet, ITEMS)
    except SystemExit as e:
        return str(e)
    return None


r = inspection_record(SHEET, ITEMS)
shown = lambda lic: (r.last_result["PHMDC-" + lic], r.last_date["PHMDC-" + lic], {0: "routine", 1: "again"}[r.last_return["PHMDC-" + lic]])
check("a passed re-inspection replaces the suspension before it", shown("LICFDD-2018-00698"), (NO, "2026-06-30", "again"))
check("two visits on one day: the later number, not the later time", shown("LICFDD-2020-00045"), (NO, "2025-10-16", "again"))
check("a re-inspection that sent the place back again", shown("made-up-1"), (YES, "2026-03-09", "again"))
check("a cancelled visit and a pre-inspection say nothing", shown("made-up-2"), (YES, "2026-03-02", "routine"))
check("only licenses with a routine visit since 2023", "PHMDC-made-up-3" in r.index, False)
g = r.loc["PHMDC-LICFDD-2018-00698"]
check("the counts are of routine visits alone", (g.n_insp, g.n_reinsp, g.n_susp, g.last_reinsp, g.viol_per, g.rf_per), (2, 2, 1, 1, 1.0, 1.0))
check("no score or letter of ours", sorted({"clean", "grade", "g", "sc"} & set(r.columns)), [])
check("a sheet it knows builds", stops(SHEET), None)
check("a result it doesn't know stops the build", "a result this build doesn't know" in (stops(SHEET.replace({"InspecResultStatus": {NO: "Passed"}})) or ""), True)
check("a visit type it doesn't know stops the build", "visit types this build doesn't know" in (stops(SHEET.replace({"InspectionType": {AGAIN: "Follow-up"}})) or ""), True)

if fails:
    print(f"FAIL {len(fails)} of {n}:")
    for f in fails:
        print("  " + f)
    sys.exit(1)
print(f"ok: all {n} inspection checks pass")
