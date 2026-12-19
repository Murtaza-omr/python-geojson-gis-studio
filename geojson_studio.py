#!/usr/bin/env python3
"""Python GeoJSON & GIS Studio — command line companion.

By Programmer Mortada / المبرمج مرتضى.

Standard library only. Validates GeoJSON (RFC 7946 basics), computes real
spherical polygon area and Haversine length, simplifies lines/rings with
Douglas-Peucker, rounds coordinates, filters by property and writes a
processed GeoJSON plus a JSON report.

Examples:
    python3 geojson_studio.py input.geojson
    python3 geojson_studio.py input.geojson --tolerance 0.001 --precision 5 \
        --filter kind=district --out processed.geojson --report report.json
    python3 geojson_studio.py input.geojson --point 44.3661 33.3152
"""

import argparse
import json
import math
import sys

R_EARTH_KM = 6371.0088
GEOM_TYPES = {
    "Point", "MultiPoint", "LineString", "MultiLineString",
    "Polygon", "MultiPolygon", "GeometryCollection",
}


def is_pos(p):
    return (
        isinstance(p, (list, tuple))
        and len(p) >= 2
        and all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
            for v in p[:2]
        )
    )


def haversine_km(a, b):
    d_lat = math.radians(b[1] - a[1])
    d_lon = math.radians(b[0] - a[0])
    s = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(a[1])) * math.cos(math.radians(b[1]))
        * math.sin(d_lon / 2) ** 2
    )
    return 2 * R_EARTH_KM * math.asin(min(1.0, math.sqrt(s)))


def line_length_km(pts):
    return sum(
        haversine_km(pts[i - 1], pts[i])
        for i in range(1, len(pts))
        if is_pos(pts[i - 1]) and is_pos(pts[i])
    )


def ring_area_km2(ring):
    total = 0.0
    n = len(ring)
    for i in range(n):
        p1, p2 = ring[i], ring[(i + 1) % n]
        if is_pos(p1) and is_pos(p2):
            d_lon = (p2[0] - p1[0]) % 360
            if d_lon > 180:
                d_lon -= 360
            total += math.radians(d_lon) * (
                2 + math.sin(math.radians(p1[1])) + math.sin(math.radians(p2[1]))
            )
    return abs(total) * R_EARTH_KM ** 2 / 2


def signed_planar(ring):
    s = 0.0
    n = len(ring)
    for i in range(n):
        p1, p2 = ring[i], ring[(i + 1) % n]
        if is_pos(p1) and is_pos(p2):
            s += (p2[0] - p1[0]) * (p2[1] + p1[1])
    return s / 2


def each_position(geom):
    if not isinstance(geom, dict):
        return
    if geom.get("type") == "GeometryCollection":
        geoms = geom.get("geometries")
        if isinstance(geoms, list):
            for g in geoms:
                yield from each_position(g)
        return

    def walk(a):
        if isinstance(a, list):
            if a and isinstance(a[0], (int, float)):
                yield a
            else:
                for item in a:
                    yield from walk(item)

    yield from walk(geom.get("coordinates"))


def _ring_length_km(ring):
    if not isinstance(ring, list) or len(ring) < 2:
        return 0.0
    total = line_length_km(ring)
    a, b = ring[0], ring[-1]
    if is_pos(a) and is_pos(b) and not (a[0] == b[0] and a[1] == b[1]):
        total += haversine_km(b, a)
    return total


def geom_length_km(g):
    if not isinstance(g, dict):
        return 0.0
    t, c = g.get("type"), g.get("coordinates")
    if t == "LineString":
        return line_length_km(c) if isinstance(c, list) else 0.0
    if t == "MultiLineString":
        return sum(line_length_km(line) for line in c if isinstance(line, list)) if isinstance(c, list) else 0.0
    if t == "Polygon":
        return sum(_ring_length_km(ring) for ring in c) if isinstance(c, list) else 0.0
    if t == "MultiPolygon":
        if not isinstance(c, list):
            return 0.0
        return sum(
            _ring_length_km(ring)
            for poly in c if isinstance(poly, list)
            for ring in poly
        )
    if t == "GeometryCollection":
        geoms = g.get("geometries")
        return sum(geom_length_km(x) for x in geoms) if isinstance(geoms, list) else 0.0
    return 0.0


def _poly_area(rings):
    if not isinstance(rings, list) or not rings:
        return 0.0
    area = ring_area_km2(rings[0] or [])
    for hole in rings[1:]:
        area -= ring_area_km2(hole or [])
    return max(0.0, area)


def geom_area_km2(g):
    if not isinstance(g, dict):
        return 0.0
    t = g.get("type")
    if t == "Polygon":
        return _poly_area(g.get("coordinates"))
    if t == "MultiPolygon":
        c = g.get("coordinates")
        return sum(_poly_area(p) for p in c) if isinstance(c, list) else 0.0
    if t == "GeometryCollection":
        geoms = g.get("geometries")
        return sum(geom_area_km2(x) for x in geoms) if isinstance(geoms, list) else 0.0
    return 0.0


def normalize_features(root):
    if not isinstance(root, dict):
        return None
    if root.get("type") == "FeatureCollection" and isinstance(root.get("features"), list):
        return root["features"]
    if root.get("type") == "Feature":
        return [root]
    if root.get("type") in GEOM_TYPES:
        return [{"type": "Feature", "properties": {}, "geometry": root}]
    return None


def _decimals(n):
    text = repr(float(n))
    if "e" in text or "E" in text:
        return 9
    return len(text.split(".")[1]) if "." in text else 0


def _bbox_of(features):
    bbox = None
    for f in features:
        g = f.get("geometry") if isinstance(f, dict) else None
        for pos in each_position(g):
            if is_pos(pos):
                if bbox is None:
                    bbox = [pos[0], pos[1], pos[0], pos[1]]
                else:
                    bbox[0] = min(bbox[0], pos[0]); bbox[1] = min(bbox[1], pos[1])
                    bbox[2] = max(bbox[2], pos[0]); bbox[3] = max(bbox[3], pos[1])
    return bbox


def validate(features, root=None):
    issues = []

    def add(sev, fi, msg):
        issues.append({"severity": sev, "feature": fi, "message": msg})

    def check_position(pos, fi, ctx):
        if not is_pos(pos):
            add("err", fi, f"Malformed position in feature {fi} ({ctx}): must be numeric [lng, lat].")
            return False
        if len(pos) > 2 and not (
            isinstance(pos[2], (int, float)) and not isinstance(pos[2], bool)
            and math.isfinite(pos[2])
        ):
            add("warn", fi, f"Non-numeric altitude in feature {fi} ({ctx}).")
        if not -180 <= pos[0] <= 180:
            add("err", fi, f"Longitude outside [-180,180] in feature {fi}: {pos[0]}")
        if not -90 <= pos[1] <= 90:
            hint = " — lat/lng look swapped" if abs(pos[1]) <= 180 and abs(pos[0]) <= 90 else ""
            add("err", fi, f"Latitude outside [-90,90] in feature {fi}: {pos[1]}{hint}")
        return True

    def check_seq(pts, fi, ctx, minimum, is_ring=False):
        if not isinstance(pts, list):
            add("err", fi, f"{ctx} in feature {fi} must be an array of positions.")
            return
        if len(pts) < minimum:
            add("err", fi, f"{ctx} in feature {fi} needs at least {minimum} positions (found {len(pts)}).")
        prev, dups, prec, anti = None, 0, False, False
        for i, pos in enumerate(pts):
            if check_position(pos, fi, ctx):
                if _decimals(pos[0]) > 6 or _decimals(pos[1]) > 6:
                    prec = True
                if prev is not None:
                    closing = (
                        is_ring and i == len(pts) - 1 and is_pos(pts[0])
                        and pos[0] == pts[0][0] and pos[1] == pts[0][1]
                    )
                    if not closing and prev[0] == pos[0] and prev[1] == pos[1]:
                        dups += 1
                    if abs(pos[0] - prev[0]) > 180:
                        anti = True
                prev = pos
            else:
                prev = None
        if dups:
            add("warn", fi, f"{ctx} in feature {fi} has {dups} consecutive duplicate position(s).")
        if prec:
            add("warn", fi, f"{ctx} in feature {fi} has coordinates beyond 6 decimals.")
        if anti:
            add("warn", fi, f"{ctx} in feature {fi} crosses the antimeridian (±180); "
                            "cut the geometry at ±180 as RFC 7946 recommends.")

    def check_ring(ring, fi, ctx, idx):
        check_seq(ring, fi, ctx, 4, is_ring=True)
        if not isinstance(ring, list) or len(ring) < 4:
            return
        a, b = ring[0], ring[-1]
        if not (is_pos(a) and is_pos(b) and a[0] == b[0] and a[1] == b[1]):
            add("err", fi, f"{ctx} in feature {fi} is not closed.")
        signed = signed_planar(ring)
        if idx == 0 and signed > 0:
            add("warn", fi, f"Winding of {ctx} in feature {fi} breaks RFC 7946 right-hand rule.")
        if idx > 0 and signed < 0:
            add("warn", fi, f"Winding of {ctx} in feature {fi} breaks the right-hand rule.")

    def check_bbox(bbox, fi, feats, ctx):
        if bbox is None:
            return
        if (
            not isinstance(bbox, list) or len(bbox) not in (4, 6)
            or any(not isinstance(v, (int, float)) or isinstance(v, bool)
                   or not math.isfinite(v) for v in bbox)
        ):
            add("warn", fi, f"Declared bbox ({ctx}) in feature {fi} is malformed: must be 4 or 6 numbers.")
            return
        declared = bbox if len(bbox) == 4 else [bbox[0], bbox[1], bbox[3], bbox[4]]
        computed = _bbox_of(feats)
        if computed and any(abs(v - computed[i]) > 1e-6 for i, v in enumerate(declared)):
            add("warn", fi, f"Declared bbox ({ctx}) does not match the data: "
                            f"declared {declared}, computed {[round(v, 6) for v in computed]}.")

    def check_geom(g, fi, ctx):
        if not isinstance(g, dict):
            add("err", fi, f"Malformed geometry in feature {fi} ({ctx}).")
            return
        t, c = g.get("type"), g.get("coordinates")
        if t not in GEOM_TYPES:
            add("err", fi, f"Unknown geometry type in feature {fi} ({ctx}): {t}")
            return
        if t == "Point":
            check_position(c, fi, ctx + " Point")
        elif t == "MultiPoint":
            check_seq(c, fi, ctx + " MultiPoint", 1)
        elif t == "LineString":
            check_seq(c, fi, ctx + " LineString", 2)
        elif t == "MultiLineString":
            if not isinstance(c, list) or not c:
                add("err", fi, f"{ctx} MultiLineString in feature {fi} must be a non-empty array of lines.")
            else:
                for i, line in enumerate(c):
                    check_seq(line, fi, f"{ctx} MultiLineString[{i}]", 2)
        elif t == "Polygon":
            if not isinstance(c, list) or not c:
                add("err", fi, f"{ctx} Polygon in feature {fi} must be a non-empty array of rings.")
            else:
                for i, ring in enumerate(c):
                    check_ring(ring, fi, f"{ctx} Polygon ring {i}", i)
        elif t == "MultiPolygon":
            if not isinstance(c, list) or not c:
                add("err", fi, f"{ctx} MultiPolygon in feature {fi} must be a non-empty array of polygons.")
            else:
                for pi, poly in enumerate(c):
                    if not isinstance(poly, list) or not poly:
                        add("err", fi, f"{ctx} MultiPolygon[{pi}] in feature {fi} is empty or malformed.")
                    else:
                        for i, ring in enumerate(poly):
                            check_ring(ring, fi, f"{ctx} MultiPolygon[{pi}] ring {i}", i)
        elif t == "GeometryCollection":
            geoms = g.get("geometries")
            if not isinstance(geoms, list):
                add("err", fi, f"{ctx} GeometryCollection in feature {fi} needs a geometries array.")
            elif not geoms:
                add("warn", fi, f"{ctx} GeometryCollection in feature {fi} is empty.")
            else:
                for i, member in enumerate(geoms):
                    check_geom(member, fi, f"{ctx} GC[{i}]")
        check_bbox(g.get("bbox"), fi, [{"geometry": g}], ctx)

    if not features:
        add("warn", -1, "FeatureCollection is empty.")
    for fi, f in enumerate(features):
        if not isinstance(f, dict) or f.get("type") != "Feature":
            add("err", fi, f"Item {fi} is not a valid Feature.")
            continue
        if "properties" not in f:
            add("warn", fi, f"Feature {fi} is missing the properties member (RFC 7946 requires it).")
        elif f["properties"] is not None and not isinstance(f["properties"], dict):
            add("err", fi, f"Feature {fi} properties is neither an object nor null.")
        if "geometry" not in f:
            add("warn", fi, f"Feature {fi} is missing the geometry member (RFC 7946 requires it).")
            continue
        if f["geometry"] is None:
            add("warn", fi, f"Feature {fi} has null geometry.")
        else:
            check_geom(f["geometry"], fi, "geometry")
        check_bbox(f.get("bbox"), fi, [f], "feature")
    if isinstance(root, dict):
        check_bbox(root.get("bbox"), -1, features, "root")
    return issues


def analyze(features):
    types, vertices, length, area = {}, 0, 0.0, 0.0
    bbox = None
    schema = {}
    for f in features:
        g = f.get("geometry") if isinstance(f, dict) else None
        t = g.get("type") if isinstance(g, dict) else "(null)"
        types[t] = types.get(t, 0) + 1
        for pos in each_position(g):
            if is_pos(pos):
                vertices += 1
                if bbox is None:
                    bbox = [pos[0], pos[1], pos[0], pos[1]]
                else:
                    bbox[0] = min(bbox[0], pos[0]); bbox[1] = min(bbox[1], pos[1])
                    bbox[2] = max(bbox[2], pos[0]); bbox[3] = max(bbox[3], pos[1])
        length += geom_length_km(g)
        area += geom_area_km2(g)
        props = f.get("properties") if isinstance(f, dict) else None
        if isinstance(props, dict):
            for key, val in props.items():
                entry = schema.setdefault(
                    key, {"key": key, "filled": 0, "types": set(), "values": set()})
                if val is not None and val != "":
                    entry["filled"] += 1
                entry["types"].add(
                    "null" if val is None else
                    "array" if isinstance(val, list) else
                    "object" if isinstance(val, dict) else
                    "boolean" if isinstance(val, bool) else
                    "number" if isinstance(val, (int, float)) else "string")
                if len(entry["values"]) < 500:
                    entry["values"].add(json.dumps(val, sort_keys=True))
    schema_list = [
        {"key": e["key"], "filled": e["filled"], "types": sorted(e["types"]),
         "unique": len(e["values"])}
        for e in sorted(schema.values(), key=lambda e: -e["filled"])
    ]
    completeness = (
        sum(e["filled"] for e in schema_list) / (len(schema_list) * len(features))
        if schema_list and features else 0.0
    )
    return {
        "features": len(features), "positions": vertices, "types": types,
        "total_length_km": round(length, 4), "total_area_km2": round(area, 4),
        "bbox": bbox, "schema": schema_list,
        "property_completeness": round(completeness, 4),
    }


def _perp_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    len2 = dx * dx + dy * dy
    if len2 == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def simplify_line(pts, tol):
    if tol <= 0 or len(pts) <= 2:
        return list(pts)
    if len(pts) > 2000:  # chunked to bound the quadratic worst case
        out = []
        for i in range(0, len(pts), 1999):
            chunk = pts[i:i + 2000]
            simplified = simplify_line(chunk, tol)
            out.extend(simplified[1:] if out else simplified)
            if i + 2000 >= len(pts):
                break
        return out
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        s, e = stack.pop()
        max_d, idx = 0.0, -1
        for i in range(s + 1, e):
            if is_pos(pts[i]):
                d = _perp_dist(pts[i], pts[s], pts[e])
                if d > max_d:
                    max_d, idx = d, i
        if idx > 0 and max_d > tol:
            keep[idx] = True
            stack.append((s, idx)); stack.append((idx, e))
    return [p for p, k in zip(pts, keep) if k]


def process_geom(g, tol, precision):
    if not isinstance(g, dict):
        return g
    t = g.get("type")

    def rnd(p):
        return [round(p[0], precision), round(p[1], precision), *p[2:]] if is_pos(p) else p

    def arr(x):
        return x if isinstance(x, list) else []

    def line(pts):
        return simplify_line([rnd(p) for p in arr(pts)], tol)

    def ring(r):
        out = line(r)
        return out if len(out) >= 4 else [rnd(p) for p in arr(r)]

    c = g.get("coordinates")
    if t == "Point":
        return {"type": t, "coordinates": rnd(c)}
    if t == "MultiPoint":
        return {"type": t, "coordinates": [rnd(p) for p in (c if isinstance(c, list) else [])]}
    if t == "LineString":
        return {"type": t, "coordinates": line(c)}
    if t == "MultiLineString":
        return {"type": t, "coordinates": [line(x) for x in (c if isinstance(c, list) else [])]}
    if t == "Polygon":
        return {"type": t, "coordinates": [ring(r) for r in (c if isinstance(c, list) else [])]}
    if t == "MultiPolygon":
        return {"type": t, "coordinates": [[ring(r) for r in (p if isinstance(p, list) else [])] for p in (c if isinstance(c, list) else [])]}
    if t == "GeometryCollection":
        geoms = g.get("geometries")
        return {"type": t, "geometries": [process_geom(x, tol, precision) for x in geoms] if isinstance(geoms, list) else []}
    return g


def point_in_ring(pt, ring):
    if not isinstance(ring, list) or any(not is_pos(p) for p in ring):
        return "invalid"
    inside = False
    n = len(ring)
    for i in range(n):
        j = i - 1
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if _perp_dist(pt, ring[j], ring[i]) < 1e-12:
            return "boundary"
        if (yi > pt[1]) != (yj > pt[1]) and pt[0] < (xj - xi) * (pt[1] - yi) / (yj - yi) + xi:
            inside = not inside
    return "inside" if inside else "outside"


def point_in_polygon(pt, rings):
    if not isinstance(rings, list) or not rings:
        return "invalid"
    outer = point_in_ring(pt, rings[0])
    if outer != "inside":
        return outer
    for hole in rings[1:]:
        h = point_in_ring(pt, hole)
        if h == "invalid":
            return "invalid"
        if h == "inside":
            return "outside"
        if h == "boundary":
            return "boundary"
    return "inside"


def _clean(text):
    return "".join(ch if ch.isprintable() else "?" for ch in str(text))


def _collect_polygons(geom, out):
    if not isinstance(geom, dict):
        return
    t = geom.get("type")
    if t == "Polygon":
        out.append(geom.get("coordinates"))
    elif t == "MultiPolygon" and isinstance(geom.get("coordinates"), list):
        out.extend(geom["coordinates"])
    elif t == "GeometryCollection" and isinstance(geom.get("geometries"), list):
        for member in geom["geometries"]:
            _collect_polygons(member, out)


def _filter_match(props, key, val):
    if not isinstance(props, dict) or key not in props:
        return False
    v = props[key]
    if v is None:
        return False
    if isinstance(v, bool):
        return val == str(v).lower()
    if isinstance(v, (int, float)):
        try:
            return float(val) == v
        except ValueError:
            return str(v) == val
    if isinstance(v, str):
        try:
            return float(val) == float(v)
        except ValueError:
            return v == val
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(description="GeoJSON validation, measurement and processing (Programmer Mortada).")
    ap.add_argument("input", help="input .geojson/.json file")
    ap.add_argument("--tolerance", type=float, default=0.0, help="Douglas-Peucker tolerance in degrees")
    ap.add_argument("--precision", type=int, default=6, help="coordinate decimals to keep")
    ap.add_argument("--filter", dest="filter", default="", help="keep features where key=value")
    ap.add_argument("--out", default="", help="write processed GeoJSON here")
    ap.add_argument("--report", default="", help="write JSON report here")
    ap.add_argument("--point", nargs=2, type=float, metavar=("LON", "LAT"),
                    help="test a point against every polygon")
    args = ap.parse_args(argv)
    if args.tolerance < 0 or not math.isfinite(args.tolerance):
        print("error: --tolerance must be a finite number >= 0", file=sys.stderr)
        return 2
    if args.precision < 0 or args.precision > 12:
        print("error: --precision must be between 0 and 12", file=sys.stderr)
        return 2
    if args.point:
        lon, lat = args.point
        if not (math.isfinite(lon) and math.isfinite(lat)
                and -180 <= lon <= 180 and -90 <= lat <= 90):
            print("error: --point lon must be in [-180,180] and lat in [-90,90]",
                  file=sys.stderr)
            return 2

    def _reject_constant(name):
        raise ValueError(f"invalid JSON constant {name}")

    try:
        with open(args.input, encoding="utf-8-sig") as fh:
            root = json.load(fh, parse_constant=_reject_constant)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: cannot read GeoJSON: {exc}", file=sys.stderr)
        return 2
    features = normalize_features(root)
    if features is None:
        print("error: root must be FeatureCollection, Feature or geometry", file=sys.stderr)
        return 2

    issues = validate(features, root)
    stats = analyze(features)
    errs = sum(1 for i in issues if i["severity"] == "err")
    warns = len(issues) - errs
    score = max(0, 100 - errs * 12 - warns * 4) if features else 0
    print(f"features={stats['features']} positions={stats['positions']} types={stats['types']}")
    print(f"length_km={stats['total_length_km']} area_km2={stats['total_area_km2']} bbox={stats['bbox']}")
    print(f"health_score={score} errors={errs} warnings={warns}")
    for issue in issues[:200]:
        print(f"  [{issue['severity']}] feature {issue['feature']}: {issue['message']}")
    if len(issues) > 200:
        print(f"  ... and {len(issues) - 200} more issues")

    if args.point:
        lon, lat = args.point
        tested = 0
        for i, f in enumerate(features):
            polys = []
            _collect_polygons(f.get("geometry") if isinstance(f, dict) else None, polys)
            if not polys:
                continue
            tested += 1
            results = [point_in_polygon([lon, lat], rings) for rings in polys]
            agg = ("boundary" if "boundary" in results else
                   "inside" if "inside" in results else
                   "invalid" if "invalid" in results else "outside")
            props = f.get("properties") if isinstance(f, dict) else None
            name = props.get("name", f"#{i}") if isinstance(props, dict) else f"#{i}"
            print(f"point ({lon}, {lat}) vs {_clean(name)}: {agg}")
        if not tested:
            print("no polygons in the data to test against")

    kept = features
    if args.filter:
        if "=" not in args.filter:
            print("error: --filter must be key=value", file=sys.stderr)
            return 2
        key, val = args.filter.split("=", 1)
        kept = [
            f for f in features
            if isinstance(f, dict) and _filter_match(f.get("properties"), key, val)
        ]
    processed = []
    for f in kept:
        if isinstance(f, dict):
            item = dict(f)
            item["geometry"] = process_geom(f.get("geometry"), args.tolerance, args.precision)
            processed.append(item)
    proc_issues = validate(processed)
    proc_errs = sum(1 for i in proc_issues if i["severity"] == "err")
    proc_stats = analyze(processed)
    print(f"processed: features={proc_stats['features']} positions={proc_stats['positions']}")
    if proc_errs:
        print(f"warning: processed output has {proc_errs} validation error(s)")

    try:
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                json.dump({"type": "FeatureCollection", "features": processed},
                          fh, ensure_ascii=False, indent=2, allow_nan=False)
            print(f"wrote {args.out}")
        if args.report:
            with open(args.report, "w", encoding="utf-8") as fh:
                json.dump({"health_score": score, "stats": stats, "issues": issues,
                           "processed": proc_stats,
                           "processed_validation_errors": proc_errs},
                          fh, ensure_ascii=False, indent=2, allow_nan=False)
            print(f"wrote {args.report}")
    except (OSError, ValueError) as exc:
        print(f"error: cannot write output: {exc}", file=sys.stderr)
        return 2
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
