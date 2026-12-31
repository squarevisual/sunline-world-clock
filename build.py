"""Build the app: dist/index.html (one file) and site/ (the website).

Path units are hundredths of a degree: x = (lon+180)*100, y = (90-lat)*100.
"""
import hashlib
import json
import math
import os
import shutil
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SRC = ROOT / "data" / "countries-50m.json"
TEMPLATE = ROOT / "src" / "app.template.html"
OUT = ROOT / "dist" / "index.html"
SITE = ROOT / "site"
EPS = 0.04  # simplification tolerance, degrees

topo = json.loads(SRC.read_text(encoding="utf-8"))
(sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]


def decode(arc):
    x = y = 0
    pts = []
    for dx, dy in arc:
        x += dx
        y += dy
        pts.append((x * sx + tx, y * sy + ty))
    return pts


def seg_dist(p, a, b):
    ax, ay = a
    vx, vy = b[0] - ax, b[1] - ay
    l2 = vx * vx + vy * vy
    t = 0 if l2 == 0 else max(0, min(1, ((p[0] - ax) * vx + (p[1] - ay) * vy) / l2))
    return math.hypot(p[0] - ax - t * vx, p[1] - ay - t * vy)


def simplify(pts):
    """Douglas-Peucker. Run per shared arc so neighbouring borders stay identical."""
    keep = {0, len(pts) - 1}
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        best, k = 0, None
        for n in range(i + 1, j):
            d = seg_dist(pts[n], pts[i], pts[j])
            if d > best:
                best, k = d, n
        if k is not None and best > EPS:
            keep.add(k)
            stack += [(i, k), (k, j)]
    return [pts[n] for n in sorted(keep)]


raw = [decode(a) for a in topo["arcs"]]
slim = [simplify(a) for a in raw]


def stitch(ids, arcs):
    pts = []
    for i in ids:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts += a if not pts else a[1:]
    return pts


def unwrap(pts):
    """Make longitudes continuous across the antimeridian."""
    out, off = [pts[0]], 0
    for a, b in zip(pts, pts[1:]):
        d = b[0] - a[0]
        off += -360 if d > 180 else 360 if d < -180 else 0
        out.append((b[0] + off, b[1]))
    if abs(out[-1][0] - out[0][0]) > 180:  # ring circles the south pole
        out += [(out[-1][0], -90), (out[0][0], -90)]
    return out


def clip(pts, edge, keep_greater):
    inside = (lambda p: p[0] >= edge) if keep_greater else (lambda p: p[0] <= edge)
    out = []
    for i, cur in enumerate(pts):
        prev = pts[i - 1]
        if inside(cur) != inside(prev):
            t = (edge - prev[0]) / (cur[0] - prev[0])
            out.append((edge, prev[1] + t * (cur[1] - prev[1])))
        if inside(cur):
            out.append(cur)
    return out


def encode(pts):
    ints = []
    for lon, lat in pts:
        p = (round((lon + 180) * 100), round((90 - lat) * 100))
        if not ints or p != ints[-1]:
            ints.append(p)
    if len(ints) < 3:
        return ""
    nums = []
    for a, b in zip(ints, ints[1:]):
        nums += [b[0] - a[0], b[1] - a[1]]
    body = "".join(str(n) if n < 0 or i == 0 else " " + str(n) for i, n in enumerate(nums))
    return f"M{ints[0][0]} {ints[0][1]}l{body}z"


def outline(pts):
    """The ring's border, leaving out the edges made by cutting at the date line or the pole."""
    ints = []
    for lon, lat in pts:
        p = (round((lon + 180) * 100), round((90 - lat) * 100))
        if not ints or p != ints[-1]:
            ints.append(p)
    if len(ints) < 3:
        return ""
    if ints[0] != ints[-1]:
        ints.append(ints[0])
    runs, run = [], []
    for a, b in zip(ints, ints[1:]):
        cut = (a[0] == b[0] and a[0] in (0, 36000)) or (a[1] == b[1] == 18000)
        if cut:
            if run:
                runs.append(run)
            run = []
        else:
            run = run + [b] if run else [a, b]
    if run:
        runs.append(run)
    return "".join(f"M{r[0][0]} {r[0][1]}L" + " ".join(f"{x} {y}" for x, y in r[1:]) for r in runs)


def on_cut(pts):
    return any(abs(abs(lon) - 180) < 1e-9 for lon, _ in pts)


paths = []
for geom in topo["objects"]["countries"]["geometries"]:
    if geom["type"] == "Polygon":
        polys = [geom["arcs"]]
    else:
        polys = geom.get("arcs", [])
    d, border, cut = "", "", False
    for poly in polys:
        for ids in poly:
            ring = stitch(ids, slim)
            if len(ring) < 4:  # tiny island: keep full detail so it does not vanish
                ring = stitch(ids, raw)
            if max(p[1] for p in ring) < -89.9:
                continue
            ring = unwrap(ring)
            for shift in (-360, 0, 360):
                moved = [(x + shift, y) for x, y in ring]
                if max(p[0] for p in moved) <= -180 or min(p[0] for p in moved) >= 180:
                    continue
                piece = clip(clip(moved, -180, True), 180, False)
                d += encode(piece)
                border += outline(piece)
                cut = cut or on_cut(piece)
    if d:
        paths.append([d, border] if cut else d)

# ---------- the app's settings: change the name or version here ----------
APP_NAME = "Sunline World Clock"
SHORT_NAME = "Sunline"              # under the icon on a phone
DESCRIPTION = "A world clock on a live day and night map. Works offline, with no ads or tracking."
VERSION = "1.0.0"
# GitHub Actions sets this; it turns on the "Source code" and "Report a problem" links.
REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "")
REPO_URL = f"https://github.com/{REPOSITORY}" if REPOSITORY else ""


def fill(text, values):
    for key, value in values.items():
        assert key in text, key
        text = text.replace(key, value)
    return text


page = fill(TEMPLATE.read_text(encoding="utf-8"), {
    "__APP_NAME__": escape(APP_NAME),
    "__VERSION__": VERSION,
    "__APP_NAME_JS__": json.dumps(APP_NAME),
    "__SHORT_NAME_JS__": json.dumps(SHORT_NAME),
    "__REPO_URL_JS__": json.dumps(REPO_URL),
})
assert page.count("__LAND__") == 1
page = page.replace("__LAND__", json.dumps(paths, separators=(",", ":")))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


# 1. the single file: open it straight from disk
write(OUT, page)

# 2. the website: the same page, installable and able to open offline
shutil.rmtree(SITE, ignore_errors=True)
head = f"""<title>{escape(APP_NAME)}</title>
<meta name="description" content="{escape(DESCRIPTION)}">
<meta property="og:title" content="{escape(APP_NAME)}">
<meta property="og:description" content="{escape(DESCRIPTION)}">
<meta property="og:type" content="website">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icons/icon-192.png">
<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">
<meta name="mobile-web-app-capable" content="yes">"""
web = fill(page, {
    "<!-- Blocks every network request: the app can only use what is inside this file. -->":
        "<!-- The page may only load its own files; it cannot contact any other server. -->",
    "img-src data:; manifest-src data:": "img-src 'self' data:; manifest-src 'self'; worker-src 'self'",
    f"<title>{escape(APP_NAME)}</title>": head,
})
write(SITE / "index.html", web)
write(SITE / "sunline-world-clock.html", page)           # offered as a download

(SITE / "icons").mkdir()
for icon in sorted((ROOT / "src" / "icons").glob("*.png")):
    shutil.copy(icon, SITE / "icons" / icon.name)

manifest = {
    "name": APP_NAME, "short_name": SHORT_NAME, "description": DESCRIPTION, "lang": "en",
    "id": "./", "start_url": "./", "scope": "./", "display": "standalone",
    "background_color": "#070b14", "theme_color": "#0b1120",
    "categories": ["utilities", "productivity", "travel"],
    "icons": [
        {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icons/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}
write(SITE / "manifest.webmanifest", json.dumps(manifest, indent=2))

cached = ["index.html", "manifest.webmanifest"] + [f"icons/{p.name}" for p in sorted((SITE / "icons").glob("*.png"))]
digest = hashlib.sha256()
for name in cached:
    digest.update((SITE / name).read_bytes())
worker = (ROOT / "src" / "site" / "sw.js").read_text(encoding="utf-8")
digest.update(worker.encode())
write(SITE / "sw.js", fill(worker, {
    "__HASH__": digest.hexdigest()[:12],
    "__FILES__": json.dumps(["./"] + cached),
}))

print(f"{len(paths)} countries; {OUT.relative_to(ROOT)} {len(page.encode())/1024:.0f} KB; website in {SITE.name}/")
