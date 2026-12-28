"""Use the installed writer's actual record/replay implementation in disposable storage."""
from copy import deepcopy
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from mountain_service import archive, api
from mountain_service.sources import IFS, HRDPS
from mountain_service.tests.test_service import forecast
from analysis.verify_nelson import verify
from hashlib import sha256

PIN = "6f99edd726585a3a8de4254bbc2ab0b97497cb21"
T = 1800000000 // 3600 * 3600
U = 10**6
now = datetime.fromtimestamp(T, timezone.utc)
with TemporaryDirectory() as scratch:
    # Load only the pinned persistence module. Its imports are the current service's
    # store and source contracts. No writer daemon or backup job runs.
    root = Path(scratch)
    source = root/"writer.py"
    source.write_bytes(subprocess.check_output(["git","show",PIN+":mountain_service/archive.py"]))
    spec = importlib.util.spec_from_file_location("mountain_service.pinned",source)
    v1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v1)
    dbfile = root/"synthetic.sqlite"
    v1.prepare(dbfile)
    with v1.connect(dbfile,write=True) as db:
        v1.configure_writer(db)
        for model in (IFS,HRDPS):
            a = model.normalize(forecast(T),now)
            b = deepcopy(a)
            b["points"]["nelson"]["values"]["temperature_2m"][6] = None
            for delay, data in [(0,a),(60,a),(120,b),(120,a),(21720,model.normalize(
                    forecast(T+21600), datetime.fromtimestamp(T+21600,timezone.utc)))]:
                at = T+delay
                msg = archive.envelope(model,model.url(now),data,at*U)
                v1.record(db,dbfile,msg,clock=lambda: (at+2)*U*1000)
        import sqlite3
        target_db = sqlite3.connect(root/"offline.sqlite")
        db.backup(target_db)
        target_db.execute("PRAGMA journal_mode=DELETE")
        target_db.close()
        (root/"offline.sqlite").chmod(0o600)
        marks = v1.watermarks(db)
        print(marks)
        assert all(s["captures"]==5 and s["cadence_gaps"]==1 for s in marks.values())
        count = db.execute("select count(*) from revision").fetchone()[0]
        assert count==6
        print("10 sightings, 6 revisions, 2 gap flags, unknown run count")
    for key in ("ifs","hrdps"):
        assert v1.as_of(dbfile,key,T*U-1) is None
        early = v1.as_of(dbfile,key,T*U)
        assert early["ingested_us"]>T*U
        assert v1.as_of(dbfile,key,(T+120)*U)["revision_sha256"]==early["revision_sha256"]
        late = v1.as_of(dbfile,key,(T+21720)*U)
        assert late["revision_sha256"]!=early["revision_sha256"]
        assert late["revision"]["forecast"]["model_issued_at"] is None
    target = T+21600
    result = verify(root/"offline.sqlite",{target:dict(status="eligible",temperature_c=1)},target,target+3600,6)
    cases = next(x for x in result if isinstance(x,list))
    print("paired at 6/12/24", [row["common_pair"] for row in cases])
    assert [row["common_pair"] for row in cases]==[True,False,False]

class Page:
    path = "/"
    def send_content(self, status, data, mime):
        print("page",self.server.whitewater_webcams,sha256(data).hexdigest())

for flag in (False,True):
    page = Page()
    page.server = type("Options",(),dict(whitewater_webcams=flag))
    api.Handler.dashboard_route(page)
print("script",sha256(api.LIVE_SCRIPT.read_bytes()).hexdigest())
print("PASS synthetic replay and renderer fingerprints")
