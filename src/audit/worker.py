"""Queue consumers. Run one or many; they coordinate only through the SQLite store."""
import json, multiprocessing as mp, os, time, uuid
from .pipeline import Auditor
from .store import Store

def work(path, auditor, batch=200, lease=60.0):
    st = Store(path); me = f"{os.getpid()}-{uuid.uuid4().hex[:8]}"
    while True:
        jobs = st.claim(me, batch, lease)
        if not jobs:
            c = st.counts()
            if not c["pending"] and not c["leased"]: return
            time.sleep(0.05); continue          # another worker holds a lease; wait for it to finish or expire
        done = []
        for key, payload in jobs:
            try:
                try: call = json.loads(payload)
                except ValueError: call = None
                done.append((key, json.dumps(auditor.audit(call).to_dict() | {"key": key}, default=str)))
            except Exception as e: st.fail(me, key, repr(e))
        st.complete(me, done)

def run_pool(path, auditor, workers=2, **kw):
    Store(path)                                   # create schema before forking
    ps = [mp.Process(target=work, args=(path, auditor), kwargs=kw) for _ in range(workers)]
    for p in ps: p.start()
    for p in ps: p.join()
    c = Store(path).counts()
    if c["pending"] or c["leased"]:               # every worker died: finish in this process
        work(path, auditor, **kw)
    return Store(path).counts()
