import os
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def test_seed_demo_runs_and_is_idempotent():
    db = Path(tempfile.mkdtemp(prefix="practax-seed-")) / "seed.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{db.as_posix()}"}
    for _ in range(2):
        r = subprocess.run([sys.executable, "-m", "app.seed_demo"], cwd=BACKEND, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
    import sqlite3
    con = sqlite3.connect(db)
    assert con.execute("select count(*) from clients").fetchone()[0] == 6
    assert con.execute("select count(*) from tds_entries").fetchone()[0] >= 10
    assert con.execute("select count(*) from users").fetchone()[0] == 1
    con.close()
