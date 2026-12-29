"""Disposable, fabricated v1 snapshots only. Run from the reviewed repository."""
import hashlib
import json
from math import sin
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parent))
from diagnose import archive, backup, run, inventory
from mountain_service import sources
from analysis.verify_nelson import load_observations
from pilot import nelson
from study import H, U, MODELS, accumulation

BASE = 1796342400  # 2026-12-04 00 UTC
THROUGH = BASE + (23*24+23)*H + 23*60
CONTEXT = {"synthetic_only":True, "gfs_hours":[72,22,50,0],
           "station_age_min":{"nelson":5,"lodge":116,"summit":176,"official":1020},
           "measured_inversion":None, "ready":True, "drops_since_start":0,
           "used_budget_mib":[2.14,512]}


def temp(hour):
    return -1.5 + 3*sin((hour-16)*.262) + 4*sin(hour*.052)


def forecast(model, at, coverage=40, change=0):
    now = datetime.fromtimestamp(at, timezone.utc)
    times = [at//H*H+j*H for j in range(model.hours)]
    run_hour = ((at-BASE)//H-3)//6*6
    short = model.key == "hrdps"
    rows = []
    for site, point in sources.POINTS.items():
        columns = {k:[] for k in sources.FORECAST_FIELDS}
        for j,t in enumerate(times):
            hour = (t-BASE)//H
            delay = round(3*sin(run_hour*.13)) + (2 if short else 0)
            rate = sum(amount*max(0,1-abs(hour-centre-delay)/9)
                       for centre,amount in [(62,.7),(136,1.4),(206,2),(294,3),
                                             (386,5),(468,1.6),(533,2.4)])
            air = temp(hour) + (.6 if short else -.4) + sin(run_hour*.18) + change
            if site == "lodge":
                air -= 6
            snow = rate*(1.14 if short else .93)*(1+.2*sin(run_hour*.12))
            for key,value in zip(columns, (round(air,1),round(snow if air < 0 else 0,2),
                                           round(11+6*sin(hour*.2)+rate,1))):
                columns[key].append(None if short and j >= coverage else value)
        rows.append(dict(**point,utc_offset_seconds=0,
                         hourly_units=dict(time="unixtime",**sources.FORECAST_FIELDS),
                         hourly=dict(time=times,**columns)))
    return model.normalize(rows, now)


def schedule():
    for j in range(192):
        for m, key in enumerate(MODELS):
            at = BASE + j*3*H + 169 + j + m*10
            # Synthetic shortening, including same-run overlap and a final 40/48.
            yield key, at, 2, forecast(archive.POINT_SOURCES[key],at,43 if j%2 and j != 191 else 40)
            if j in (9,70,120):
                yield key, at+300, 1, forecast(archive.POINT_SOURCES[key],at+300,43 if j%2 and j != 191 else 40)


MORNING = BASE + (24*24+15)*H + 29*60  # Dec 28, 08:29 Nelson


def morning_schedule():
    """396 synthetic sightings. Last three per model follow the 390 evening fixture."""
    # Offset retrieval schedule so the prior check ends at 21:06 Nelson on Dec 27.
    for key, at, delay, data in schedule():
        count = sum(x is not None for x in data["points"]["lodge"]["values"]["snowfall"])
        shifted = at + 7*H
        yield key, shifted, delay, forecast(archive.POINT_SOURCES[key], shifted, count)
    for j in range(3):
        for m, key in enumerate(MODELS):
            at = BASE + (24*24 + 7 + 3*j)*H + 361 + j + m*10
            yield key, at, 2, forecast(archive.POINT_SOURCES[key], at, (43, 40, 43)[j])


def digest(folder):
    return hashlib.sha256((folder/backup.MANIFEST).read_bytes()).hexdigest()


def fixture(root, records=None, writer=archive, through=THROUGH):
    # Only create fresh fixture files. Never uses operator inputs.
    path = root/"dummy.sqlite"
    folder = root/"ww05a-detached"
    folder.mkdir(mode=0o700)
    if path.exists():
        raise FileExistsError
    writer.prepare(path)
    with writer.connect(path, write=True) as db:
        writer.configure_writer(db)
        for key, at, delay, data in schedule() if records is None else records:
            source = archive.POINT_SOURCES[key]
            packet = archive.envelope(source,source.url(None),data,at*U)
            writer.record(db,path,packet,clock=lambda:(at+delay)*U*1000)
    with patch.object(backup.time, "time", return_value=through):
        backup.snapshot(path,folder)
    return folder


def observations(path, start, end):
    features = []
    for j,t in enumerate(range(start,end,H)):
        if j % 37 == 4:
            continue
        props = dict(CLIMATE_IDENTIFIER="1145M29", STN_ID=6839, ID=str(t),
                     UTC_DATE=datetime.fromtimestamp(t,timezone.utc).strftime("%Y-%m-%dT%H:00:00Z"),
                     LOCAL_DATE=None, LOCAL_HOUR=None, TEMP=round(temp((t-BASE)//H),1),
                     TEMP_FLAG="M" if j%81 == 0 else None, FLAG=None)
        features.append(dict(type="Feature", properties=props,
                             geometry=dict(type="Point",coordinates=[-117.305278,49.491389])))
    path.write_text(json.dumps(dict(type="FeatureCollection", features=features)))
    return load_observations([path],start,end)


def demo(root):
    folder = fixture(root)
    summary = run(folder,digest(folder))
    with archive.connect(folder/backup.DATABASE) as db:
        series = inventory(db,THROUGH*U)
    for line in series.values():
        line.order()
    start = BASE + 48*H
    end = start + 14*24*H
    obs = observations(root/"dummy.json",start,end)
    pilot = nelson(series,obs,start,end)
    target = BASE + 400*H
    print("# SYNTHETIC demonstration only\n")
    print("Fabricated data throughout. No evidence of local skill. Context outside v1 follows.\n")
    print("`"+json.dumps(CONTEXT)+"`\n")
    print("## SYNTHETIC compact diagnostic stdout\n\n```json")
    print(json.dumps(summary,allow_nan=False,separators=(",",":")))
    print("```\n\n## SYNTHETIC overnight ending Dec 20 at 09 Nelson\n")
    print("Hours before start | IFS cm | HRDPS cm | absolute difference cm\n---:|---:|---:|---:")
    for lead in (96,72,48,36,24,12,7,6,0):
        values = [accumulation(series[k].select(target-(17+lead)*H)[0],target-17*H,target)
                  for k in MODELS]
        cells = [f"{x[0]:.2f}" if x else "—" for x in values]
        cells.append(f"{abs(values[0][0]-values[1][0]):.2f}" if all(values) else "—")
        print(lead,"|"," | ".join(cells))
    print("\n## SYNTHETIC Lodge overnight decisions at 16 Nelson\n")
    print("Tier (cm) | IFS | HRDPS | joint | split | joint count\n---|---:|---:|---:|---:|---")
    row = summary["overnight"]
    for j, label in enumerate((">0","≥5","≥10","≥15","≥25","≥40")):
        print(label,*[f"| {row[k][j]}" for k in ("ifs","hrdps","joint","split")],
              "|", "▰"*row["joint"][j] or "—")
    print(f"\n{row['both']} complete pairs in {row['n']} targets. All tiers use complete pairs.")
    print("\n## SYNTHETIC Nelson °C on common hours only\n")
    print("Lead | targets | forecast pairs | scored | method | bias | MAE | RMSE | median AE\n"
          "---:|---:|---:|---:|---|---:|---:|---:|---:")
    for h, result in pilot.items():
        c = result["coverage"]
        for key, s in result["paired"].items():
            print(h,"|",c["targets"],"|",c["forecast_pair"],"|",s["n"],"|",key,
                  *[f"| {s[x]:.3f}" for x in ("bias","mae","rmse","median_abs")])
    print("\nSynthetic hourly errors share weather and targets. Ranking withheld.")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        demo(Path(folder))
