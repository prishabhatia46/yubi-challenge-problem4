"""python -m audit.cli calls.jsonl [--db audit.db] [--workers N] [--out report.jsonl]"""
import argparse, json, os
from .pipeline import Auditor
from .store import Store
from .worker import run_pool

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("--db", default="audit.db")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--out", default="report.jsonl"); ap.add_argument("--policy")
    a = ap.parse_args(argv)
    from . import config
    auditor = Auditor(cfg=config.load(a.policy))
    with open(a.input, encoding="utf-8", errors="replace") as f:
        print("ingest:", Store(a.db).ingest(line for line in f if line.strip()))
    print("queue:", run_pool(a.db, auditor, a.workers))
    with open(a.out, "w", encoding="utf-8") as f:
        for r in Store(a.db).export(): f.write(json.dumps(r) + "\n")
    print("report:", a.out)

if __name__ == "__main__": main()
