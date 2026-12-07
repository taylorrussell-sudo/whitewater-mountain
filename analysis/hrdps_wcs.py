"""One-off HRDPS WCS crops and offline native-grid qualification (GDAL 3)."""

import argparse
import hashlib
import json
from math import floor, isfinite
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen

from mountain_service.sources import FREEZING, LODGE, NELSON, profile_coverage

from .fetch_nelson import AGENT, now_utc
from .verify_nelson import HOUR, parse_utc

PRESSURES = (925, 900, 875, 850, 800, 750)
FIELDS = {f"{kind}{p}": f"HRDPS.CONTINENTAL.PRES_{kind}.{p}" for p in PRESSURES for kind in ("TT", "GZ")}
FIELDS.update({field: f"HRDPS.CONTINENTAL_{field}" for field in ("P0", "GZ", "TT")})
ENDPOINT = "https://geo.weather.gc.ca/geomet"
LOCAL = ("long(-117.33,-117.11)", "lat(49.41,49.52)")
LIMIT = 64 * 1024
NATIVE_AFFINE = (-14.8324700, 0.0225, 0, 16.7112510, 0, -0.0225)
NATIVE_POLE = {"Latitude of the southern pole (GRIB convention)": -36.08852,
               "Longitude of the southern pole (GRIB convention)": -114.694858,
               "Axis rotation (GRIB convention)": 0}
SITES = {"nelson": NELSON, "lodge_area": LODGE}


def crop_url(field, run, valid, subset=LOCAL):
    return ENDPOINT + "?" + urlencode([
        ("SERVICE", "WCS"), ("VERSION", "2.0.1"), ("REQUEST", "GetCoverage"),
        ("COVERAGEID", FIELDS[field]), ("SUBSETTINGCRS", "EPSG:4326"),
        ("SUBSET", subset[0]), ("SUBSET", subset[1]), ("FORMAT", "image/tiff"),
        ("TIME", valid), ("DIM_REFERENCE_TIME", run),
    ])


def fetch(run, valids, output):
    cycle = parse_utc(run, hourly=True)
    if cycle % (6 * HOUR) or not 1 <= len(valids) <= 3 or len(set(valids)) != len(valids):
        raise ValueError("Choose one 00/06/12/18Z cycle and up to three distinct forecast hours")
    if any(not 0 <= parse_utc(t, hourly=True) - cycle <= 48 * HOUR for t in valids):
        raise ValueError("Valid hour must be within the HRDPS horizon")
    output.mkdir(mode=0o700)
    with (output / "manifest.jsonl").open("x", encoding="utf-8") as manifest:
        for index, valid in enumerate(valids, 1):
            for field in FIELDS:
                url = crop_url(field, run, valid)
                with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=20) as response:
                    body = response.read(LIMIT + 1)
                    content_type = response.headers.get_content_type()
                if len(body) > LIMIT:
                    raise ValueError("WCS crop exceeded 64 KiB")
                name = f"hour-{index}-{field}.tif"
                (output / name).write_bytes(body)
                manifest.write(json.dumps({"file": name, "field": field, "run": run, "valid": valid,
                                           "url": url, "content_type": content_type, "bytes": len(body),
                                           "retrieved_utc": now_utc(),
                                           "sha256": hashlib.sha256(body).hexdigest()}) + "\n")
                if not is_tiff(body, content_type):
                    raise ValueError(f"WCS returned {content_type} for {field}. See private manifest and response.")


def is_tiff(body, content_type):
    return content_type == "image/tiff" and body[:4] in {b"II*\0", b"MM\0*"}


def valid_value(value, field, nodata=None):
    if value is None or not isfinite(value) or value == nodata:
        return None
    if field == "P0":
        low, high = 35_000, 110_000
    elif field.startswith("TT"):
        low, high = -100, 65
    elif field == "GZ":
        low, high = -500, 8500
    else:
        low, high = 1, 8500
    return value if low <= value <= high else None


def surface_and_profile(values):
    pressure = valid_value(values["P0"], "P0")
    terrain = valid_value(values["GZ"], "GZ")
    air = valid_value(values["TT"], "TT")
    if None in (pressure, terrain):
        return {"crossings": None, "reason": "invalid_surface", "ground_gpm": terrain}
    levels = []
    below_ground = []
    for p in PRESSURES:
        z = valid_value(values[f"GZ{p}"], f"GZ{p}")
        t = valid_value(values[f"TT{p}"], f"TT{p}")
        if p * 100 >= pressure or (z is not None and z <= terrain + 2):
            below_ground.append(p)
            z = t = None
        levels.append((z, t))
    crossings, evidence = profile_coverage(levels, terrain + 2, pressures=PRESSURES)
    evidence["missing_hpa"] = [p for p in evidence["missing_hpa"] if p not in below_ground]
    lowest = evidence["lowest_sampled_m"]
    # A surface-to-first-level bracket is a terrain-influenced diagnostic.
    # Skip the bracket if any potentially above-ground pressure level was missing below it.
    above = [(z, t) for p, (z, t) in zip(PRESSURES, levels) if p not in below_ground]
    surface_bracket = None
    if above and air is not None and None not in above[0]:
        z, t = above[0]
        if air * t < 0:
            surface_bracket = terrain + 2 + (z - terrain - 2) * (-air) / (t - air)
    return {**evidence, "crossings": crossings, "below_terrain_hpa": below_ground,
            "ground_gpm": terrain, "surface_pressure_pa": pressure, "surface_air_c": air,
            "first_sample_above_2m_gpm": lowest - terrain - 2 if lowest is not None else None,
            "surface_bracket_gpm": surface_bracket}


def cell_at(dataset, source_srs, x, y):
    from osgeo import gdal, osr

    transform = osr.CoordinateTransformation(source_srs, dataset.GetSpatialRef())
    px, py, *_ = transform.TransformPoint(x, y)
    if not isfinite(px) or not isfinite(py):
        return None
    col, row = gdal.ApplyGeoTransform(gdal.InvGeoTransform(dataset.GetGeoTransform()), px, py)
    if 0 <= col < dataset.RasterXSize and 0 <= row < dataset.RasterYSize:
        return floor(col), floor(row)
    return None


def centre(dataset, cell):
    from osgeo import gdal

    col, row = cell
    return gdal.ApplyGeoTransform(dataset.GetGeoTransform(), col + 0.5, row + 0.5)


def sample(dataset, cell, field):
    if cell is None:
        return None
    band = dataset.GetRasterBand(1)
    col, row = cell
    if not band.GetMaskBand().ReadAsArray(col, row, 1, 1)[0, 0]:
        return None
    return valid_value(float(band.ReadAsArray(col, row, 1, 1)[0, 0]), field, band.GetNoDataValue())


def frame_rows(manifest, run, valid):
    rows = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["run"] != run or row["valid"] != valid:
            continue
        field = row["field"]
        expected = urlsplit(crop_url(field, run, valid))
        actual = urlsplit(row["url"])
        if (field in rows or Path(row["file"]).name != row["file"]
                or (actual.scheme, actual.netloc, actual.path) != (expected.scheme, expected.netloc, expected.path)
                or parse_qs(actual.query) != parse_qs(expected.query)):
            raise ValueError("Unexpected, duplicate or mixed WCS crop request")
        rows[field] = row
    if rows.keys() != FIELDS.keys():
        raise ValueError("Incomplete WCS frame")
    return rows


def native_grid(path):
    from osgeo import gdal

    gdal.UseExceptions()
    native = gdal.Open(str(path))
    native_srs = native.GetSpatialRef()
    if (native.GetDriver().ShortName != "GRIB" or native_srs is None or native_srs.IsDerivedGeographic() != 1
            or (native.RasterXSize, native.RasterYSize) != (2540, 1290)):
        raise ValueError("Expected the reviewed HRDPS rotated native GRIB geometry")
    crs = json.loads(native_srs.ExportToPROJJSON())
    pole = {row["name"]: row["value"] for row in crs["conversion"]["parameters"]}
    ellipsoid = crs["base_crs"]["datum"]["ellipsoid"]
    if (pole != NATIVE_POLE or ellipsoid.get("radius") != 6_371_229
            or any(abs(a - b) > 1e-6 for a, b in zip(native.GetGeoTransform(), NATIVE_AFFINE))):
        raise ValueError("Native HRDPS geometry changed; recalibrate before decoding")
    return native


def decode(manifest, native_path, run, valid):
    from osgeo import gdal, osr

    native = native_grid(native_path)
    wgs84 = osr.SpatialReference()
    wgs84.ImportFromEPSG(4326)
    wgs84.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    rows = frame_rows(manifest, run, valid)
    values = {site: {} for site in SITES}
    geometry = None
    cells = {}
    for field, row in rows.items():
        path = manifest.parent / row["file"]
        if path.stat().st_size > LIMIT:
            raise ValueError("WCS crop exceeds limit")
        body = path.read_bytes()
        if (not is_tiff(body, row["content_type"]) or len(body) != row["bytes"]
                or hashlib.sha256(body).hexdigest() != row["sha256"]):
            raise ValueError("Unverified TIFF or mismatched response checksum")
        crop = gdal.Open(str(path))
        srs = crop.GetSpatialRef()
        if crop.RasterCount != 1 or not srs or not srs.IsSame(wgs84):
            raise ValueError("Expected one band on the WGS84 crop grid")
        geom = (crop.RasterXSize, crop.RasterYSize, crop.GetGeoTransform())
        if geometry is not None and geom != geometry:
            raise ValueError("Fields must share the same crop geometry")
        geometry = geom
        for key, site in SITES.items():
            xy = site["longitude"], site["latitude"]
            pixel = cell_at(crop, wgs84, *xy)
            native_cell = cell_at(native, wgs84, *xy)
            centre_cell = cell_at(native, srs, *centre(crop, pixel)) if pixel is not None else None
            matches = native_cell is not None and native_cell == centre_cell
            cells[key] = {"crop_pixel": pixel, "native_pixel": native_cell, "same_native_cell": matches}
            values[key][field] = sample(crop, pixel, field) if matches else None
    return {"run": run, "valid": valid, "geometry": geometry, "attribution": "Environment and Climate Change Canada",
            "sites": {key: {**cells[key], **surface_and_profile(value), "values": value}
                      for key, value in values.items()}}


def match_gfs(frames, payload, retrieved):
    at = datetime.fromtimestamp(parse_utc(retrieved), timezone.utc)
    guidance = FREEZING.normalize(payload, at)
    if guidance is None:
        raise ValueError("No eligible GFS pressure profile")
    index = {at: i for i, at in enumerate(guidance["times"])}
    for frame in frames:
        i = index.get(parse_utc(frame["valid"]))
        frame["gfs_lodge_area"] = {"retrieved_utc": retrieved, "model_issued_at": guidance["model_issued_at"],
                                   "returned_point": guidance["returned_grid_point"],
                                   "matched": i is not None,
                                   "crossings": guidance["crossings"][i] if i is not None else None,
                                   "coverage": guidance["hourly_coverage"][i] if i is not None else None}
    return frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    retrieve = sub.add_parser("fetch")
    retrieve.add_argument("--output", required=True, type=Path)
    extract = sub.add_parser("decode")
    extract.add_argument("--manifest", required=True, type=Path)
    extract.add_argument("--native-grid-grib", required=True, type=Path)
    extract.add_argument("--gfs", type=Path)
    extract.add_argument("--gfs-retrieved-utc")
    for command in (retrieve, extract):
        command.add_argument("--run", required=True)
        command.add_argument("--valid", required=True, action="append")
    args = parser.parse_args()
    try:
        if args.command == "fetch":
            fetch(args.run, args.valid, args.output)
        else:
            frames = [decode(args.manifest, args.native_grid_grib, args.run, t) for t in args.valid]
            if (args.gfs is None) != (args.gfs_retrieved_utc is None):
                raise ValueError("Supply both the GFS response and its retrieval UTC")
            if args.gfs:
                match_gfs(frames, json.loads(args.gfs.read_bytes()), args.gfs_retrieved_utc)
            print(json.dumps(frames, indent=2, allow_nan=False))
    except (KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
        parser.exit(2, f"WCS research stopped: {exc}\n")


if __name__ == "__main__":
    main()
