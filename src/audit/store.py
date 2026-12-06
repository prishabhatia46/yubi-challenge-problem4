"""Durable work queue on SQLite. Processing is at-least-once; each call's result is recorded exactly once."""
import hashlib, json, sqlite3, time

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(key TEXT PRIMARY KEY, digest TEXT, payload TEXT, state TEXT DEFAULT 'pending',
  tries INTEGER DEFAULT 0, owner TEXT, expires REAL, error TEXT);
CREATE INDEX IF NOT EXISTS jobs_state ON jobs(state, tries);
CREATE TABLE IF NOT EXISTS results(key TEXT PRIMARY KEY, report TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS conflicts(key TEXT, digest TEXT, payload TEXT, PRIMARY KEY(key, digest));
"""

class Store:
    def __init__(self, path, max_tries=3, clock=time.time):
        self.max_tries, self.clock = max_tries, clock
        self.db = sqlite3.connect(path, timeout=60, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL"); self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(SCHEMA)

    def _tx(self, fn):
        self.db.execute("BEGIN IMMEDIATE")
        try: out = fn()
        except BaseException:
            self.db.execute("ROLLBACK"); raise
        self.db.execute("COMMIT"); return out

    @staticmethod
    def identify(line):
        """(key, digest, payload). Unparseable input is still queued so it surfaces as UNAUDITABLE."""
        try:
            obj = json.loads(line); payload = json.dumps(obj, sort_keys=True, separators=(",", ":"))
            cid = obj.get("id", obj.get("call_id")) if isinstance(obj, dict) else None
        except ValueError: payload, cid = line, None
        digest = hashlib.sha256(payload.encode("utf-8", "surrogatepass")).hexdigest()
        return (f"id:{cid}" if cid is not None else f"sha:{digest}"), digest, payload

    def ingest(self, lines):
        """Same id + same content is ignored; same id + different content is recorded as a conflict."""
        def run():
            n = {"new": 0, "duplicate": 0, "conflict": 0}
            for line in lines:
                key, digest, payload = self.identify(line)
                if self.db.execute("INSERT OR IGNORE INTO jobs(key,digest,payload) VALUES(?,?,?)", (key, digest, payload)).rowcount:
                    n["new"] += 1
                elif self.db.execute("SELECT digest FROM jobs WHERE key=?", (key,)).fetchone()[0] == digest:
                    n["duplicate"] += 1
                else:
                    self.db.execute("INSERT OR IGNORE INTO conflicts VALUES(?,?,?)", (key, digest, payload)); n["conflict"] += 1
            return n
        return self._tx(run)

    def claim(self, owner, limit=200, lease=60.0):
        """Fresh jobs go out in batches. A job that was in a failed attempt is retried alone, so one
        poison call cannot drag its batch neighbours into the failed state."""
        def run():
            now = self.clock()
            self.db.execute("UPDATE jobs SET state='failed', error=coalesce(error,'lease expired') "
                            "WHERE state='leased' AND expires<=? AND tries>=?", (now, self.max_tries))
            self.db.execute("UPDATE jobs SET state='pending', owner=NULL WHERE state='leased' AND expires<=?", (now,))
            rows = self.db.execute("SELECT key,payload FROM jobs WHERE state='pending' AND tries>0 LIMIT 1").fetchall()
            if not rows:
                rows = self.db.execute("SELECT key,payload FROM jobs WHERE state='pending' AND tries=0 LIMIT ?", (limit,)).fetchall()
            self.db.executemany("UPDATE jobs SET state='leased', owner=?, expires=?, tries=tries+1 WHERE key=?",
                                [(owner, now + lease, k) for k, _ in rows])
            return rows
        return self._tx(run)

    def complete(self, owner, items):
        """Commit [(key, report_json)] for jobs this owner still holds. Stale workers are ignored."""
        def run():
            n = 0
            for key, report in items:
                if self.db.execute("UPDATE jobs SET state='done', owner=NULL WHERE key=? AND state='leased' AND owner=?",
                                   (key, owner)).rowcount:
                    self.db.execute("INSERT INTO results VALUES(?,?)", (key, report)); n += 1
            return n
        return self._tx(run)

    def fail(self, owner, key, error):
        self._tx(lambda: self.db.execute(
            "UPDATE jobs SET state=CASE WHEN tries>=? THEN 'failed' ELSE 'pending' END, owner=NULL, error=? "
            "WHERE key=? AND state='leased' AND owner=?", (self.max_tries, error, key, owner)))

    def counts(self):
        c = {"pending": 0, "leased": 0, "done": 0, "failed": 0}
        c.update(dict(self.db.execute("SELECT state,count(*) FROM jobs GROUP BY state")))
        c["conflicts"] = self.db.execute("SELECT count(*) FROM conflicts").fetchone()[0]
        return c

    def export(self):
        """Every call appears; failed and conflicting ones are reported for review, never as clean."""
        for (rep,) in self.db.execute("SELECT report FROM results"): yield json.loads(rep)
        for key, err in self.db.execute("SELECT key,error FROM jobs WHERE state='failed'"):
            yield {"key": key, "status": "FAILED", "errors": [err]}
        for key, digest in self.db.execute("SELECT key,digest FROM conflicts"):
            yield {"key": key, "status": "CONFLICT", "errors": [f"different content for same id: {digest[:12]}"]}
