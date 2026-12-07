"""
Step 5 (optional) - Scale the 3D-printable objects for the Bambu Lab H2D.

Reads the STL files written by notebooks/02_silence_analysis.ipynb (sized for the A1 Mini)
and writes copies scaled by SCALE to outputs/silence/3d/H2D/. One uniform factor is used for
every object, so the encodings, the 45° skirt and the fit between multi-part files are unchanged.
The originals are not touched.

  python scripts/scale_h2d.py
"""
import numpy as np
import trimesh

from paths import OUTPUTS

SCALE = 3.0
PLATE = (300.0, 320.0, 325.0)     # mm, the zone both H2D nozzles can reach
SRC = OUTPUTS / "silence" / "3d"
DST = SRC / "H2D"


def scaled(path):
    mesh = trimesh.load_mesh(path)
    mesh.apply_scale(SCALE)
    if path.name.startswith("C_"):
        # Lie Object C on its back, face up: every slot, groove and letter is then an open pocket and the
        # plinth stands on the face, so nothing overhangs. All of its parts turn about the same axis.
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        mesh.apply_translation([0, 0, C_LIFT])
    return mesh


C_LIFT = -(trimesh.load_mesh(SRC / "C_void_relief.stl").bounds[0][1]) * SCALE

for path in sorted(SRC.rglob("*.stl")):
    rel = path.relative_to(SRC)
    if rel.parts[0] == "H2D":
        continue
    mesh = scaled(path)
    out = DST / rel.parent / f"{path.stem}_H2D.stl"
    out.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(out)
    check = trimesh.load_mesh(out)
    ext = check.extents
    if (ext > PLATE).any():
        raise SystemExit(f"{out.name}: {ext.round(1)} mm does not fit {PLATE}")
    ratio = check.volume / trimesh.load_mesh(path).volume
    print(f"{str(out.relative_to(DST)):52s} {ext[0]:.0f} × {ext[1]:.0f} × {ext[2]:.0f} mm, z from {check.bounds[0][2]:.2f}, "
          f"{'watertight' if check.is_watertight else 'NOT watertight'}, volume ×{ratio:.2f}")
