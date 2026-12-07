"""Build the Datalog database D from the NTSB CAROL JSON export.

Usage: python3 extract_facts.py carol.json [outdir]   (default outdir: data)

Writes one CSV file per predicate; kb.rls imports them with @import.
Only *coded* data is used (findings and CICTT events), never the narratives or
the ProbableCause text.
"""
import csv
import json
import os
import sys
import re
from collections import defaultdict


def slug(text):
    """Turn a code name into a safe identifier part, e.g. 'Main landing gear' -> 'main_landing_gear'."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def main(path, outdir="data"):
    data = json.load(open(path, encoding="utf-8"))
    rows = defaultdict(list)
    for r in data:
        occ = f"o{r['MKey']}"
        rows["event"].append((occ,))  # the accident = Event
        rows["ntsb_number"].append((occ, r["NTSBNumber"]))
        rows["event_class"].append((occ, r["EventType"]))
        for v in r.get("Vehicles") or []:
            vn = v["VehicleNumber"]
            veh = f"v{r['MKey']}_{vn}"
            rows["vehicle"].append((veh, occ))
            for vi in (v.get("VehicleIds") or [])[:1]:
                if vi.get("DamageLevel"):
                    rows["vehicle_damage"].append((veh, vi["DamageLevel"]))
            for f in v.get("Findings") or []:
                fid = f"f{r['MKey']}_{vn}_{f['FindingNumber']}"
                rows["finding"].append((fid, veh))
                rows["tier1"].append((fid, f["finding_Tier1Name"]))
                rows["tier2"].append((fid, f["finding_Tier2Name"]))
                rows["tier3"].append((fid, f["finding_Tier3Name"]))
                rows["tier4"].append((fid, f["finding_Tier4Name"]))
                if f.get("finding_ModifierName"):
                    rows["modifier"].append((fid, f["finding_ModifierName"]))
                if f.get("InProbableCause"):
                    rows["in_probable_cause"].append((fid,))
                # aircraft findings name a system (tier 3) and a component (tier 4)
                # of this aircraft: one individual per aircraft and code
                if f["finding_Tier1Name"] == "Aircraft":
                    t2, t3, t4 = f["finding_Tier2Name"], f["finding_Tier3Name"], f["finding_Tier4Name"]
                    sysid = f"y{r['MKey']}_{vn}_{slug(t3)}"
                    rows["system_t2"].append((sysid, t2))
                    rows["system_t3"].append((sysid, t3))
                    if t4 in ("(general)", ""):
                        rows["finding_part"].append((fid, sysid))
                    else:
                        partid = f"p{r['MKey']}_{vn}_{slug(t3)}_{slug(t4)}"
                        rows["part_t4"].append((partid, t4))
                        rows["part_t3"].append((partid, t3))
                        rows["part_of"].append((partid, sysid))
                        rows["finding_part"].append((fid, partid))
            for e in v.get("Events") or []:
                # one step of the CICTT sequence of events
                sid = f"s{r['MKey']}_{vn}_{e['EventNumber']}"
                rows["seq_event"].append((sid, veh))
                rows["seq_group"].append((sid, e["CICTTEventSOEGroup"]))
                rows["seq_phase"].append((sid, e["CICTTPhaseSOEGroup"]))
                rows["seq_kind"].append((sid, e["Tier2Name"]))
                if e.get("IsDefiningEvent"):
                    rows["defining_step"].append((sid,))
    os.makedirs(outdir, exist_ok=True)
    total = 0
    for pred, tuples in rows.items():
        tuples = list(dict.fromkeys(tuples))  # one fact per tuple
        with open(os.path.join(outdir, pred + ".csv"), "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(tuples)
        total += len(tuples)
    print(f"{len(rows)} predicates, {total} facts written to {outdir}/", file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:])
