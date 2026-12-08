#!/usr/bin/env python3
"""Offline reference CLI. Deliberately lacks an official approval command."""
import argparse
import csv
import hashlib
import json
import platform
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = {
    "tourism": ("scenario,capacity_people_per_day,revenue_usd_per_person,quadratic_usd_per_person_squared,baseline_people_per_day", "optimization"),
    "tennis": ("match_id,split,point_winners", "prediction"),
    "evaluation": ("option,quality_score,cost_usd", "evaluation"),
}


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def raw_path(case):
    return ROOT / "research" / "raw" / (case + ".csv")


def read_case(case, path):
    header, _ = CASES[case]
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f, strict=True)
        fields = header.split(",")
        ensure(next(reader, []) == fields, "schema/units mismatch")
        rows = list(reader)
    ensure(bool(rows), "missing data")
    ensure(all(len(r) == len(fields) and all(v.strip() for v in r) for r in rows), "missing or extra fields")
    ensure(len({r[0] for r in rows}) == len(rows), "duplicate entity")
    return rows


def fmt(x):
    return str(x)


def tourism(rows, independent=False):
    out = []
    for name, cap, a, b, baseline in rows:
        cap, a, b, baseline = int(cap), F(a), F(b), int(baseline)
        ensure(0 <= baseline <= cap <= 100_000 and a >= 0 and b > 0, "infeasible or out-of-budget parameters")
        def j(n):
            return a*n-b*n*n
        if independent:
            # Concavity: evaluate nearest integers to the clipped vertex.
            v = min(F(cap), max(F(0), a/(2*b)))
            lo = v.numerator // v.denominator
            choices = {0, cap, lo, min(cap, lo+1)}
        else:
            choices = range(cap+1)
        n = max(choices, key=lambda k: (j(k), -k))
        out.append({"scenario":name,"people_per_day":n,"objective_usd_per_day":fmt(j(n)), "baseline_usd_per_day":fmt(j(baseline))})
    return out


def tennis(rows, independent=False):
    for _, split, s in rows:
        ensure(split in {"train","test"} and len(s)>1 and set(s)<={"0","1"}, "invalid split or points")
    samples = {k:[(a,b) for _,split,s in rows if split==k for a,b in zip(s,s[1:])] for k in ("train","test")}
    tr, te = samples["train"],samples["test"]
    ensure(bool(tr) and bool(te), "train/test must both be present")
    if independent:
        # Independently group per-prefix counts, then compute the score via cell totals.
        p = {a:F(1+sum(aa==a and b=="1" for aa,b in tr),2+sum(aa==a for aa,_ in tr)) for a in "01"}
        err = sum(sum(aa==a and bb==b for aa,bb in te)*(p[a]-int(b))**2 for a in "01" for b in "01")/len(te)
    else:
        counts = Counter(tr)
        p = {a:F(counts[a,"1"]+1,counts[a,"0"]+counts[a,"1"]+2) for a in "01"}
        err = sum((p[a]-int(b))**2 for a,b in te)/len(te)
    return {"p_next_1":{k:fmt(v) for k,v in p.items()},"brier":fmt(err),"baseline_brier":"1/4","test_points":len(te)}


def evaluation(rows, independent=False):
    data = [(k,F(q),F(c)) for k,q,c in rows]
    ql,qh=min(x[1] for x in data),max(x[1] for x in data)
    cl,ch=min(x[2] for x in data),max(x[2] for x in data)
    ensure(qh>ql and ch>cl, "constant indicator, cannot min-max scale")
    out = {}
    for w in (F(1,5),F(3,5),F(4,5)):
        if independent:
            scores=[(k,1-(w*(qh-q)/(qh-ql)+(1-w)*(c-cl)/(ch-cl))) for k,q,c in data]
        else:
            scores=[(k,w*(q-ql)/(qh-ql)+(1-w)*(ch-c)/(ch-cl)) for k,q,c in data]
        out[fmt(w)]=[[k,fmt(v)] for k,v in sorted(scores,key=lambda pair:(-pair[1],pair[0]))]
    return out


def result(case, independent):
    return globals()[case](read_case(case,raw_path(case)), independent)


def make_candidate(case, path):
    raw = raw_path(case)
    raw_hash = digest(raw)
    metrics = result(case, False)
    ensure(raw_hash == digest(raw), "input changed during experiment")
    out = {"schema":1, "case":case, "state":"candidate", "data":"synthetic", "input_sha256":raw_hash,
           "runner_sha256":digest(Path(__file__)), "environment":platform.python_version(),
           "reproduce":f"python3 mraf_cli.py run {case} --out CANDIDATE.json",
           "metrics":metrics}
    with path.open("x",encoding="utf-8",newline="\n") as f:
        json.dump(out,f,ensure_ascii=False,indent=2,sort_keys=True)
        f.write("\n")
    return out


CANDIDATE_FIELDS = {
    "schema", "case", "state", "data", "input_sha256", "runner_sha256",
    "environment", "reproduce", "metrics",
}


def no_duplicate_keys(pairs):
    result = {}
    for k, v in pairs:
        ensure(k not in result, f"duplicate JSON key: {k}")
        result[k] = v
    return result


def review(case, path, expected_sha256=None):
    raw_candidate = path.read_bytes()
    candidate_hash = hashlib.sha256(raw_candidate).hexdigest()
    if expected_sha256 is not None:
        ensure(re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is not None, "invalid expected candidate SHA-256")
        ensure(candidate_hash == expected_sha256, "candidate does not match handed-off SHA-256")
    rec = json.loads(raw_candidate, object_pairs_hook=no_duplicate_keys)
    ensure(isinstance(rec, dict) and set(rec) == CANDIDATE_FIELDS, "unknown or missing candidate fields")
    ensure(rec["reproduce"] == f"python3 mraf_cli.py run {case} --out CANDIDATE.json", "invalid reproduction entry point")
    ensure(rec.get("schema")==1 and rec.get("state")=="candidate" and rec.get("data")=="synthetic", "invalid candidate state/provenance")
    ensure(rec.get("case")==case and rec.get("input_sha256")==digest(raw_path(case)), "candidate/input version mismatch")
    ensure(rec.get("runner_sha256")==digest(Path(__file__)), "runner version mismatch")
    ensure(result(case, True)==rec.get("metrics"), "independent recomputation disagrees")
    ensure(candidate_hash==digest(path) and rec["input_sha256"]==digest(raw_path(case)), "input or candidate changed during review")
    return {"case":case,"decision":"recommend_pass","candidate_sha256":candidate_hash,"human_approval":"not_recorded",
            "limitations":"programmatic cross-check, not independent human review"}


def disclosure(path):
    out = ["# Report on Use of AI (training draft)", "", "Human verification and anonymization remain pending.", ""]
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        row = json.loads(line, object_pairs_hook=no_duplicate_keys)
        keys = {"tool","model","purpose","task_id","artifact","kind","human_verification","timestamp_utc"}
        ensure(isinstance(row, dict) and keys <= row.keys() and all(isinstance(row[k], str) and row[k].strip() for k in keys), f"missing or invalid disclosure fields at record {i}")
        stamp = datetime.fromisoformat(row["timestamp_utc"].replace("Z", "+00:00"))
        ensure(stamp.tzinfo is not None and stamp.utcoffset() == timezone.utc.utcoffset(stamp), f"timestamp must be UTC at record {i}")
        ensure(row["kind"] in {"chat","translation","completion","other"}, f"invalid AI-use category at record {i}")
        if row["kind"]=="chat":
            ensure(all(isinstance(row.get(k),str) and row[k].strip() for k in ("input","output")),f"missing chat evidence at record {i}")
        out += [f"## AI-{i} | {row['tool']} ({row['model']})",f"Task: {row['task_id']} | Time: {row['timestamp_utc']}",f"Purpose: {row['purpose']}",
                f"Affected: {row['artifact']} | Human verification: {row['human_verification']}"]
        for label,k in [("Query","input"),("Output","output")]:
            if k in row:
                out += [f"{label}:",str(row[k])]
        out += [f"Suggested placement: cite AI-{i} at the affected content and list the tool in References.",""]
    ensure(len(out)>4,"AI-use log empty")
    return "\n".join(out)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command", required=True)
    for name in ("run","review"):
        p=sub.add_parser(name)
        p.add_argument("case",choices=CASES)
        p.add_argument("--out" if name=="run" else "--candidate",type=Path,required=True)
        if name=="review":
            p.add_argument("--expected-sha256",help="candidate digest independently received at handoff")
    p=sub.add_parser("disclosure")
    p.add_argument("log",type=Path)
    args=parser.parse_args()
    try:
        if args.command=="disclosure":
            print(disclosure(args.log))
            return 0
        r=make_candidate(args.case,args.out) if args.command=="run" else review(args.case,args.candidate,args.expected_sha256)
        print(json.dumps(r,ensure_ascii=False,sort_keys=True))
        return 0
    except (OSError, ValueError, TypeError, AttributeError, ZeroDivisionError, csv.Error) as e:
        print(f"BLOCKED: {e}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
