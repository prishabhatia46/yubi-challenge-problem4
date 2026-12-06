import json, os, multiprocessing as mp, random
import pytest
from audit.gen import make_call
from audit.pipeline import Auditor, train_threat_model
from audit.store import Store
from audit.worker import run_pool, work


def lines(n, seed=1):
    rng = random.Random(seed); return [json.dumps(make_call(rng, "a")[0]) for _ in range(n)]

class Clock:
    t = 1000.0
    def __call__(self): return self.t

def test_duplicates_ignored_and_conflicts_keep_original(tmp_path):
    s = Store(tmp_path / "q.db")
    assert s.ingest(['{"id":1,"a":1}', '{"a":1,"id":1}', '{"id":1,"a":2}']) == {"new": 1, "duplicate": 1, "conflict": 1}
    assert json.loads(s.claim("w")[0][1])["a"] == 1
    assert any(r["status"] == "CONFLICT" for r in s.export())

def test_expired_lease_is_reclaimed_and_stale_worker_cannot_commit(tmp_path):
    c = Clock(); s = Store(tmp_path / "q.db", clock=c); s.ingest(['{"id":1}'])
    key = s.claim("dead", lease=10)[0][0]
    assert s.claim("other") == []
    c.t += 11
    assert s.claim("new")[0][0] == key
    assert s.complete("dead", [(key, "{}")]) == 0 and s.complete("new", [(key, "{}")]) == 1
    assert s.complete("new", [(key, "{}")]) == 0

def test_poison_job_is_parked_without_dragging_neighbours(tmp_path):
    c = Clock(); s = Store(tmp_path / "q.db", max_tries=3, clock=c); s.ingest([f'{{"id":{i}}}' for i in range(5)])
    poison = "id:2"
    for _ in range(50):
        batch = s.claim("w", limit=5, lease=1)
        if not batch: break
        if any(k == poison for k, _ in batch): c.t += 2        # worker "crashes": nothing committed
        else: s.complete("w", [(k, "{}") for k, _ in batch])
    assert s.counts()["done"] == 4 and s.counts()["failed"] == 1
    assert [r["key"] for r in s.export() if r.get("status") == "FAILED"] == [poison]

def test_invalid_json_surfaces_as_unauditable(tmp_path, aud):
    p = tmp_path / "q.db"; Store(p).ingest(["{not json"]); work(p, aud)
    assert next(Store(p).export())["status"] == "UNAUDITABLE"

def test_concurrent_workers_record_each_call_once(tmp_path, aud):
    p = str(tmp_path / "q.db"); data = lines(600); Store(p).ingest(data)
    c = run_pool(p, aud, workers=4, batch=7)
    keys = [r["key"] for r in Store(p).export()]
    assert c["done"] == 600 and len(keys) == len(set(keys)) == 600
    assert Store(p).ingest(data)["duplicate"] == 600

def _crash(path):
    Store(path).claim("crasher", limit=10, lease=0.2); os._exit(1)

def test_real_process_crash_loses_nothing(tmp_path, aud):
    p = str(tmp_path / "q.db"); Store(p).ingest(lines(30))
    q = mp.Process(target=_crash, args=(p,)); q.start(); q.join()
    work(p, aud, batch=10)
    assert Store(p).counts()["done"] == 30

def test_exported_results_carry_the_original_call_key(tmp_path, aud):
    p = tmp_path / "q.db"; Store(p).ingest(lines(5)); work(p, aud)
    rows = list(Store(p).export())
    assert len(rows) == 5 and all("key" in r and "status" in r for r in rows)
