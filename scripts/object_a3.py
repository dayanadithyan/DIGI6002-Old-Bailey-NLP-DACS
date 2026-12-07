"""
Object A3 - the testimony column without supports or posts (redesign of Object A2).

One layer per decade, 1720s at the base; three sectors (same-sex, other sexual, non-sexual).
At the middle of each layer, in a flat band at least PLATEAU tall, sector area outside the spine
is exactly proportional to the share of contested trials with printed testimony. Where a share
rises from one decade to the next the sector widens on a 45° ramp centred on the boundary, so
nothing overhangs; where it falls the step is a flat ledge, as in A2. The three free-standing
100% posts are gone: the engraved ring on the base marks 100%, and the year line marks 1786.
Bare spine = 0%; the spine is always joined to the non-sexual sector, which never reaches 0%.
Year inlays are V-cut, with roofs at 45°, so they also print without supports.
Reads outputs/silence/tables/silence_by_decade_contested.csv (notebooks/02_silence_analysis.ipynb).

  python scripts/object_a3.py      (then scripts/scale_h2d.py for the Bambu H2D)
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import manifold3d
import pandas as pd
import trimesh
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from shapely import affinity
from shapely.geometry import Point, Polygon, box as sbox
from shapely.ops import unary_union

from paths import OUTPUTS

SILENCE = OUTPUTS / "silence"
D3 = SILENCE / "3d"
MULTI = D3 / "A3_multipart"
GROUPS = ["Same-sex", "Other sexual", "Non-sexual"]
PART = {"Same-sex": "A3_part_1_same_sex", "Other sexual": "A3_part_2_other_sexual", "Non-sexual": "A3_part_3_non_sexual"}
COLOUR = {"base": "#b8b8b8", "labels": "#1a1a1a", "Same-sex": "#d1495b", "Other sexual": "#edae49", "Non-sexual": "#2a6fbb"}
DECADES = list(range(1720, 1911, 10))
POOLED = range(1740, 1771, 10)            # same-sex only: 3 to 7 trials per decade, shown as one share
BREAK_YEAR = 1786
BASE_H, LAYER_H, R_CORE, R_MAX, GAP_DEG = 2.0, 5.0, 1.5, 20.5, 6.0     # 306 mm tall at 3x, inside the H2D's 325
PLATEAU = 0.8                             # minimum flat band at the exact radius in each layer; ramps use the rest
SPAN = 360 / len(GROUPS)
R_PLATE = 31.0                            # wide enough for the rim names, and a broad foot for a tall column
RIM_TEXT = {"Same-sex": "SAME-SEX TRIALS", "Other sexual": "OTHER SEXUAL", "Non-sexual": "NON-SEXUAL"}
CAP, YEAR_CAP, TRACK, RAISE, INLAY = 3.9, 4.2, 0.8, 0.8, 0.8     # letter height, extra spacing, rim relief, inlay depth (mm)
YEARS_SAME_SEX, YEARS_OTHER = [1786, 1850, 1900], [1798, 1850, 1900]   # a line at the exact year, number above it
HEIGHT = BASE_H + LAYER_H * len(DECADES)

# ---- Values ------------------------------------------------------------------
src = pd.read_csv(SILENCE / "tables" / "silence_by_decade_contested.csv")
src = src[src.group.isin(GROUPS) & src.decade.isin(DECADES)][["group", "decade", "n", "testimony"]].copy()
src["with_testimony"] = (src.n * src.testimony).round().astype(int)
src["pooled"] = (src.group == "Same-sex") & src.decade.isin(POOLED)
src["share_shown"] = src.testimony
p = src[src.pooled]
src.loc[src.pooled, "share_shown"] = p.with_testimony.sum() / p.n.sum()
src["radius_mm"] = np.sqrt(R_CORE**2 + src.share_shown * (R_MAX**2 - R_CORE**2))
assert len(src) == len(GROUPS) * len(DECADES)
src.to_csv(D3 / "A3_column_values.csv", index=False)


# ---- Geometry ----------------------------------------------------------------
def extrude(poly, h, z):
    m = trimesh.util.concatenate([trimesh.creation.extrude_polygon(g, h) for g in getattr(poly, "geoms", [poly])])
    m.apply_translation([0, 0, z])
    return m


def profile(radii):
    # (r, z) outline of one sector, decade by decade: 45° ramp centred on each boundary where the radius rises,
    # flat ledge where it falls. Split wherever the sector is at 0%, each part overlapping the spine by 0.1 mm.
    zb = lambda i: BASE_H + i * LAYER_H
    pts = [(R_CORE, zb(0)), (radii[0], zb(0))]
    for i in range(1, len(radii)):
        lo, hi = radii[i - 1], radii[i]
        if hi > lo:
            assert hi - lo <= LAYER_H - PLATEAU, "ramp too steep for the layer"
            pts += [(lo, zb(i) - (hi - lo) / 2), (hi, zb(i) + (hi - lo) / 2)]
        elif hi < lo:
            pts += [(lo, zb(i)), (hi, zb(i))]
    pts += [(radii[-1], zb(len(radii))), (R_CORE, zb(len(radii)))]
    parts = Polygon(pts).buffer(0)
    out = []
    for q in getattr(parts, "geoms", [parts]):
        if q.area < 1e-3:
            continue
        _, z0, _, z1 = q.bounds
        out.append(q.union(sbox(R_CORE - 0.1, z0, R_CORE + 0.01, z1)).simplify(1e-6))
    return out


def revolve(poly, a0, a1):
    ring = np.array(poly.exterior.coords)
    if not poly.exterior.is_ccw:
        ring = ring[::-1]
    m = trimesh.creation.revolve(ring, angle=np.radians(a1 - a0), cap=True, sections=max(8, int((a1 - a0) / 1.5)))
    if m.volume < 0:
        m.invert()
    m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(a0), [0, 0, 1]))
    return m


def union(meshes):
    return trimesh.boolean.union(meshes, engine="manifold")


def weld(m):
    # Drop vertices closer than 1 µm before export: STL stores float32, and such pairs would collapse
    # on load and leave edges shared by four faces.
    out = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                                              tri_verts=np.asarray(m.faces, np.uint32))).simplify(1e-3).to_mesh()
    return trimesh.Trimesh(out.vert_properties[:, :3], out.tri_verts)


def glyphs(text, cap):
    # One (polygon, x centre) per character, baseline at 0, letters centred on their own x; DejaVu Sans Bold.
    font = FontProperties(family="DejaVu Sans", weight="bold")
    scale = cap / TextPath((0, 0), "H", size=100, prop=font).get_extents().height
    out, x = [], 0.0
    for ch in text:
        if ch == " ":
            x += 0.45 * cap
            continue
        poly = Polygon()
        for ring in TextPath((0, 0), ch, size=100, prop=font).to_polygons():
            poly = poly.symmetric_difference(Polygon(ring).buffer(0))     # inner rings become holes
        poly = affinity.scale(poly, scale, scale, origin=(0, 0))
        poly = poly.buffer(0.07)                      # keep every stroke at least two 0.4 mm lines wide
        x0, _, x1, _ = poly.bounds
        out.append((affinity.translate(poly, -(x0 + x1) / 2), x + (x1 - x0) / 2))
        x += x1 - x0 + TRACK
    return out, x - TRACK


def rim_label(text, angle):
    # Curved text, read from outside: baseline on the outer edge, letters upright towards the spine.
    letters, width = glyphs(text, CAP)
    r = R_PLATE - 0.5
    return unary_union([affinity.translate(affinity.rotate(poly, angle + np.degrees((x - width / 2) / (r - CAP / 2)) + 90, origin=(0, 0)),
                                           r * np.cos(t), r * np.sin(t))
                        for poly, x in letters for t in [np.radians(angle) + (x - width / 2) / (r - CAP / 2)]])


def year_labels(years, angle, side):
    # Years on a flat sector face at this angle; side=+1 if the face looks towards increasing angle.
    a = np.radians(angle)
    radial, up = np.array([np.cos(a), np.sin(a), 0]), np.array([0, 0, 1.0])
    normal = side * np.array([-np.sin(a), np.cos(a), 0])
    right = np.cross(up, normal)
    out = []
    for y in years:
        z = BASE_H + (y - DECADES[0]) / 10 * LAYER_H
        letters, width = glyphs(str(y), YEAR_CAP)
        mid = 0.5 * R_MAX * (right @ radial)
        shapes = unary_union([sbox(mid - 0.3 * R_MAX, -0.6, mid + 0.3 * R_MAX, 0.6)] +
                             [affinity.translate(g, mid + x - width / 2, 1.3) for g, x in letters])
        steps = 8                                    # V-cut: each step deeper drops every roof by as much, so roofs are 45°
        for k in range(steps + 1):
            t = INLAY * k / steps
            g = shapes if k == 0 else shapes.intersection(affinity.translate(shapes, 0, -t))
            g = unary_union([q for q in getattr(g, "geoms", [g]) if q.area > 0.02]).simplify(0.01).buffer(-0.002 * k, join_style=2)   # no slivers, no shared walls
            if g.is_empty:
                continue
            m = extrude(g, t + 0.5, -t)              # each step overlaps the last; past the face, so the cut leaves no skin
            T = np.eye(4); T[:3, :3] = np.column_stack([right, up, normal]); T[2, 3] = z
            m.apply_transform(T)
            out.append(m)
    return union(out)


plate = Point(0, 0).buffer(R_PLATE, quad_segs=128)
ring = Point(0, 0).buffer(R_MAX + 0.4, quad_segs=64).difference(Point(0, 0).buffer(R_MAX - 0.4, quad_segs=64))
base = [extrude(plate, BASE_H - 0.6, 0), extrude(plate.difference(ring), 0.6, BASE_H - 0.6),
        extrude(Point(0, 0).buffer(R_CORE, quad_segs=48), HEIGHT - 1, 1)]

bodies = {"base": union(base)}
for j, g in enumerate(GROUPS):
    a0 = 90 - SPAN / 2 + j * SPAN + GAP_DEG / 2
    a1 = a0 + SPAN - GAP_DEG
    rows = src[src.group == g].sort_values("decade")
    body = union([revolve(q, a0, a1) for q in profile(rows.radius_mm.to_numpy())])
    if g == "Same-sex":                           # vertical groove marks the pooled decades
        r = rows[rows.pooled].radius_mm.iloc[0]
        z0 = BASE_H + (POOLED[0] - DECADES[0]) / 10 * LAYER_H
        body = trimesh.boolean.difference([body, extrude(sbox(-0.6, r - 0.8, 0.6, r + 1), len(POOLED) * LAYER_H, z0)], engine="manifold")
    bodies[g] = body

a0_non = 90 - SPAN / 2 + 2 * SPAN + GAP_DEG / 2      # non-sexual sector: faces at a0_non and a1_non stay exposed
a1_non = a0_non + SPAN - GAP_DEG
filled = dict(bodies)                                # sectors before the year labels are let in
cutter = union([year_labels(YEARS_SAME_SEX, a1_non, 1), year_labels(YEARS_OTHER, a0_non, -1)])
years = trimesh.boolean.intersection([cutter, bodies["Non-sexual"]], engine="manifold")
rim_polys = [rim_label(RIM_TEXT[g], 90 + j * SPAN) for j, g in enumerate(GROUPS)]
rim = union([extrude(poly, RAISE, BASE_H) for poly in rim_polys])
rim_bonded = union([extrude(poly, RAISE + 0.2, BASE_H - 0.2) for poly in rim_polys])
bodies["Non-sexual"] = trimesh.boolean.difference([bodies["Non-sexual"], cutter], engine="manifold")
bodies["labels"] = trimesh.util.concatenate([years, rim])

# ---- Export and checks -------------------------------------------------------
MULTI.mkdir(parents=True, exist_ok=True)
column = union([m for k, m in bodies.items() if k != "labels"] + [rim_bonded])    # single piece: years are recessed, rim text raised
files = {D3 / "A3_testimony_column.stl": column, MULTI / "A3_part_0_base_spine.stl": bodies["base"]}
files |= {MULTI / f"{PART[g]}.stl": bodies[g] for g in GROUPS}
files[MULTI / "A3_part_4_labels.stl"] = bodies["labels"]
for path, m in files.items():
    weld(m).export(path)
    m = trimesh.load_mesh(path)
    print(f"{path.name:34s} {' × '.join(f'{e:.0f}' for e in m.extents)} mm, bodies {m.body_count}, "
          f"{'watertight' if m.is_watertight else 'NOT watertight'}, {m.volume / 1000:.1f} cm³")

full = np.pi * (R_MAX**2 - R_CORE**2) * (SPAN - GAP_DEG) / 360
for g in GROUPS:                                  # slice the mesh and measure area against the share
    worst = 0
    for row in src[src.group == g].itertuples():
        z = BASE_H + (row.decade - DECADES[0]) / 10 * LAYER_H + LAYER_H / 2
        # slice through the flat band, outside the spine
        slab = trimesh.boolean.intersection([filled[g], extrude(Point(0, 0).buffer(2 * R_PLATE).difference(
            Point(0, 0).buffer(R_CORE, quad_segs=48)), PLATEAU / 2, z - PLATEAU / 4)], engine="manifold")
        area = slab.volume / (PLATEAU / 2) if len(slab.faces) else 0
        worst = max(worst, abs(area / full - row.share_shown))
    print(f"{g}: largest difference between sliced area and share = {worst:.2%}")

down = column.face_normals[:, 2] < -np.cos(np.radians(45.5))   # steeper than 45° and facing down
down &= column.triangles_center[:, 2] > 0.01                     # the bottom sits on the plate
print(f"Faces overhanging more than 45°: {column.area_faces[down].sum():.2f} mm² "
      f"(V-cut steps in the year inlays, each {INLAY / 8:.2f} mm deep)")
for j, (g, poly) in enumerate(zip(GROUPS, rim_polys)):
    t = [(np.degrees(np.arctan2(x.centroid.y, x.centroid.x)) - 90 - j * SPAN + 180) % 360 - 180 for x in poly.geoms]
    print(f"{RIM_TEXT[g]}: spans {max(t) - min(t):.0f}° of {SPAN:.0f}°")


def kept(poly, width):      # share of a letter left after removing everything thinner than width
    return poly.buffer(-width / 2).buffer(width / 2).intersection(poly).area / poly.area


chars = sorted(set("".join(RIM_TEXT.values()) + "".join(map(str, YEARS_SAME_SEX + YEARS_OTHER))) - {" "})
for ch in chars:
    g = glyphs(ch, CAP if not ch.isdigit() else YEAR_CAP)[0][0][0]
    hole = min([Polygon(i).area for q in getattr(g, "geoms", [g]) for i in q.interiors], default=np.nan)
    ok = kept(g, 0.8) > 0.93
    print(f"  {ch}: {kept(g, 0.8):.0%} of area at least 0.8 mm wide, smallest hole {hole:.2f} mm2{'' if ok else '  CHECK'}")
for g, poly in zip(GROUPS, rim_polys):
    q = list(poly.geoms)
    print(f"{RIM_TEXT[g]}: {len(q)} letters, smallest gap {min(a.distance(b) for i, a in enumerate(q) for b in q[i+1:]):.2f} mm, "
          f"radius {min(Point(0, 0).distance(x) for x in q):.1f} to {max(Point(0, 0).hausdorff_distance(x) for x in q):.1f} mm")

# ---- Preview -----------------------------------------------------------------
def render(azim, elev=22, size=640):
    img = np.ones((size, size, 3)); zb = np.full((size, size), -np.inf)
    a, e = np.radians(azim), np.radians(elev - 90)
    R = np.array([[1, 0, 0], [0, np.cos(e), -np.sin(e)], [0, np.sin(e), np.cos(e)]]) @ \
        np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    mid = column.bounds.mean(axis=0); s = size / (1.15 * column.extents.max())
    light = np.array([0.35, 0.45, 0.82]); light /= np.linalg.norm(light)
    for name, m in bodies.items():      # labels come last and sit flush, hence the small depth bias
        P = (m.vertices - mid) @ R.T; P[:, :2] = P[:, :2] * s + size / 2
        col = np.array(matplotlib.colors.to_rgb(COLOUR[name]))
        for t, n in zip(P[m.faces], m.face_normals @ R.T):
            lo = np.maximum(np.floor(t[:, :2].min(0)).astype(int), 0); hi = np.minimum(np.ceil(t[:, :2].max(0)).astype(int), size - 1)
            (ax, ay), (bx, by), (cx, cy) = t[:, :2]
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-9 or (hi < lo).any():
                continue
            gx, gy = np.meshgrid(np.arange(lo[0], hi[0] + 1) + 0.5, np.arange(lo[1], hi[1] + 1) + 0.5)
            w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
            w1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
            zz = w0 * t[0, 2] + w1 * t[1, 2] + (1 - w0 - w1) * t[2, 2]
            sub = (slice(lo[1], hi[1] + 1), slice(lo[0], hi[0] + 1))
            ok = (w0 >= 0) & (w1 >= 0) & (w0 + w1 <= 1) & (zz + 0.1 * (name == "labels") > zb[sub])
            zb[sub][ok] = zz[ok]
            img[sub][ok] = col * (0.45 + 0.55 * abs(n @ light))
    return img[::-1]


fig, axes = plt.subplots(1, 3, figsize=(15, 5.6))
for ax, (az, title) in zip(axes, [(180, "Same-sex facing you"), (60, "Other sexual facing you"), (300, "Non-sexual facing you")]):
    ax.imshow(render(az)); ax.set_title(title, fontsize=10, loc="left"); ax.axis("off")
fig.legend([plt.Rectangle((0, 0), 1, 1, color=COLOUR[g]) for g in GROUPS], GROUPS, loc="lower center", ncol=3, frameon=False)
fig.savefig(SILENCE / "figures" / "fig7d_object_A3_preview.png", dpi=110, bbox_inches="tight")
