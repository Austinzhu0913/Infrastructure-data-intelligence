"""Join WDI data to Natural Earth boundaries and generate offline SVG maps."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
from html import escape
from pipeline import ACCESS, COUNTRIES, INDICATORS

BOUNDARIES = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_110m_admin_0_countries.geojson"
COLORS = ("#e3f3f0", "#a8d9ce", "#53aa9e", "#18796f", "#084c49")
BREAKS = (10, 25, 50, 75, 100)
MISSING = "#b7b9bf"


def read_boundaries():
    with urlopen(BOUNDARIES, timeout=90) as r:
        raw = r.read()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def select_features(collection):
    matches = {}
    for feature in collection["features"]:
        p = feature["properties"]
        keys = {p.get("ISO_A3"), p.get("ADM0_A3"), p.get("ISO_A3_EH")}
        for code in keys.intersection(COUNTRIES):
            if code in matches:
                raise ValueError(f"Duplicate boundary for {code}")
            if feature["geometry"]["type"] not in ("Polygon", "MultiPolygon"):
                raise ValueError(f"Unsupported geometry for {code}")
            matches[code] = feature
    if set(matches) != set(COUNTRIES):
        raise ValueError(f"Unmatched countries: {set(COUNTRIES) - set(matches)}")
    return matches


def gap_color(value):
    if value is None:
        return MISSING
    if not 0 <= value <= 100:
        raise ValueError("Gap outside percentage bounds")
    return next(c for b, c in zip(BREAKS, COLORS) if value <= b)


def number(value):
    return None if value in ("", None) else float(value)


def polygon_path(geometry):
    polys = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    # Equirectangular display, 5.1 px/degree. No distance or area inference.
    def xy(pt):
        return f"{(pt[0] - 59)*5.1+45:.2f},{(55-pt[1])*5.1+88:.2f}"
    return " ".join("M " + " L ".join(xy(pt) for pt in ring) + " Z"
                    for poly in polys for ring in poly)


def maps(gaps_path, out_dir, boundaries=None):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if boundaries is None:
        boundaries, digest = read_boundaries()
    else:
        digest = "test fixture"
    geo = select_features(boundaries)
    rows = list(csv.DictReader(Path(gaps_path).open(encoding="utf-8")))
    if not rows or len({r["year"] for r in rows}) != 1:
        raise ValueError("Expected one nonempty comparison year")
    year = rows[0]["year"]
    summary = []
    features = []
    for indicator in ACCESS:
        lookup = {r["country"]: r for r in rows if r["indicator"] == indicator}
        if set(lookup) != set(COUNTRIES):
            raise ValueError(f"Incomplete comparison grid for {indicator}")
        title = INDICATORS[indicator][0].title()
        parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="850" height="540" viewBox="0 0 850 540">',
                 '<rect width="850" height="540" fill="#f7fafb"/>',
                 f'<text x="30" y="36" font-size="24" fill="#183448" font-family="Arial">{escape(title)} gap | {year}</text>',
                 '<text x="30" y="59" font-size="13" font-family="Arial" fill="#526675">Percentage of population without the service or not using it</text>',
                 '<g stroke="#fff" stroke-width="0.6" fill-rule="evenodd">']
        values = []
        for code, feature in sorted(geo.items()):
            r = lookup[code]
            gap = number(r["gap_percentage_points"])
            people = number(r["estimated_people_without_access"])
            name = feature["properties"].get("ADMIN", code)
            tooltip = f"{name}: {gap:.2f} percentage points" if gap is not None else f"{name}: no observation"
            parts.append(f'<path d="{polygon_path(feature["geometry"])}" fill="{gap_color(gap)}"><title>{escape(tooltip)}</title></path>')
            props = {"country": code, "name": name, "year": int(year), "indicator": indicator,
                     "gap_pp": gap, "estimated_people_without_access": people, "status": r["status"]}
            features.append({"type": "Feature", "geometry": feature["geometry"], "properties": props})
            values.append((code, gap, people))
        parts.append("</g>")
        for i,(label,color) in enumerate(zip(("0–10",">10–25",">25–50",">50–75",">75–100","Missing"), COLORS+(MISSING,))):
            x = 30 + i*132
            parts.append(f'<rect x="{x}" y="456" width="18" height="13" fill="{color}"/><text x="{x+23}" y="467" font-size="12" font-family="Arial">{label}</text>')
        parts += ['<text x="30" y="499" font-size="11" fill="#526675" font-family="Arial">Source: World Bank WDI; Natural Earth 1:110m (v5.1.2). Selected economies only.</text>',
                  '<text x="30" y="518" font-size="11" fill="#526675" font-family="Arial">Boundaries are illustrative and do not imply an institutional position. Missing is not zero.</text>', "</svg>"]
        filename = indicator.replace(".", "_") + ".svg"
        (out / filename).write_text("\n".join(parts), encoding="utf-8")
        observed = [(c,g,p) for c,g,p in values if g is not None]
        with_population = [p for _,g,p in observed if p is not None]
        largest = max(observed, key=lambda x: x[1]) if observed else (None,None,None)
        summary.append({"indicator":indicator,"year":int(year),"countries_observed":len(observed),
                        "countries_with_population_estimate":len(with_population),
                        "estimated_people_without_access_observed_countries":sum(with_population) if with_population else None,
                        "highest_gap_country":largest[0],"highest_gap_pp":largest[1]})
    (out / "access_gaps.geojson").write_text(json.dumps({"type":"FeatureCollection","features":features}), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps({"boundary_source":BOUNDARIES,"boundary_sha256":digest,
                                                 "comparison_year":year,"indicators":summary},indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gaps",default="outputs/access_gaps.csv")
    p.add_argument("--output",default="outputs/maps")
    a = p.parse_args()
    maps(a.gaps,a.output)
