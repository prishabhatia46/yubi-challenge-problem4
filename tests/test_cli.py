import json, random
from audit import cli
from audit.gen import make_call
from helpers import BASE, call

def test_cli_end_to_end_writes_one_report_row_per_call(tmp_path, capsys):
    rng = random.Random(1); src = tmp_path / "in.jsonl"
    rows = [json.dumps(make_call(rng, "a")[0]) for _ in range(20)] + ["{broken json"]
    src.write_text("\n".join(rows) + "\n", encoding="utf-8")
    out = tmp_path / "r.jsonl"
    cli.main([str(src), "--db", str(tmp_path / "q.db"), "--workers", "1", "--out", str(out)])
    reports = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    assert len(reports) == 21 and sum(r["status"] == "UNAUDITABLE" for r in reports) == 1

def test_cli_rerun_does_not_duplicate_results(tmp_path):
    src = tmp_path / "in.jsonl"; src.write_text(json.dumps(call(BASE)) + "\n", encoding="utf-8")
    args = [str(src), "--db", str(tmp_path / "q.db"), "--workers", "1", "--out", str(tmp_path / "r.jsonl")]
    cli.main(args); cli.main(args)
    assert len((tmp_path / "r.jsonl").read_text().splitlines()) == 1
