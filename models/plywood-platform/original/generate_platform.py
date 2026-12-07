"""Generate the plywood platform STEP assembly and two 1:1 laser sheets.

Requires cadquery and ezdxf. Run: python generate_platform.py
Use --reference-dir to include the four earlier corner models and check clearance.
All dimensions are in millimetres. Y = 0 is the side the lid comes out of.
"""
import argparse
from dataclasses import dataclass
from math import tan
from pathlib import Path

import cadquery as cq
import ezdxf
from OCP.BRepTools import BRepTools_WireExplorer
from OCP.BRep import BRep_Tool


THICKNESS = 2.85
JOINT_CLEARANCE = 0.15  # Total dimensional clearance after cutting.
BASE_WIDTH, BASE_DEPTH = 580.0, 400.0
LID_TOP = 80.0
FOOT_WIDTH, FOOT_DEPTH, FOOT_RADIUS = 88.0, 116.0, 7.0
FOOT_CLEARANCE = 1.0  # Per side, before adding any CAM kerf compensation.
FOOT_CENTERS = {
    # Initial spacing from the photographs. Replace with measurements of the assembly.
    # X right, Y toward the back, as seen from the lid extraction side.
    1: (488.0, 75.0),   # Front right.
    2: (92.0, 75.0),    # Front left.
    3: (92.0, 325.0),   # Rear left.
    4: (488.0, 325.0),  # Rear right, motor stand.
}
SHEET_SIZE = (750.0, 450.0)
EPS = 1.0e-5
Z_AXIS = (0, 0, 1)
ORIGIN = (0, 0, 0)


@dataclass
class Part:
    name: str
    flat: cq.Shape
    installed: cq.Shape


def block(x0, x1, y0, y1, z0=0.0, z1=THICKNESS):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))


def rounded_plate(x, y, width, depth, radius, z0=0.0, z1=THICKNESS):
    return (
        cq.Workplane("XY")
        .workplane(offset=z0)
        .center(x, y)
        .rect(width, depth)
        .extrude(z1 - z0)
        .edges("|Z")
        .fillet(radius)
        .val()
    )


def slot(x, y, length, width, angle=0):
    return (
        cq.Workplane("XY")
        .workplane(offset=-1)
        .center(x, y)
        .slot2D(length, width, angle)
        .extrude(THICKNESS + 2)
        .val()
    )


def round_hole(x, y, diameter):
    return cq.Solid.makeCylinder(
        diameter / 2, THICKNESS + 2, cq.Vector(x, y, -1), cq.Vector(0, 0, 1)
    )


def upright(shape, offset, side=False):
    turned = shape.rotate(ORIGIN, (1, 0, 0), 90)
    if side:
        return turned.rotate(ORIGIN, Z_AXIS, 90).translate((offset, 0, 0))
    return turned.translate((0, offset + THICKNESS, 0))


def make_parts():
    t = THICKNESS
    fit = JOINT_CLEARANCE / 2
    left_feet = (FOOT_CENTERS[2][0], FOOT_CENTERS[3][0])
    right_feet = (FOOT_CENTERS[1][0], FOOT_CENTERS[4][0])
    x0 = max(left_feet) + FOOT_WIDTH / 2 + 4
    x1 = min(right_feet) - FOOT_WIDTH / 2 - 4
    y0, y1 = 32.0, BASE_DEPTH - 32.0
    lid_x0, lid_x1 = x0 - 32, x1 + 20
    lid_y0, lid_y1 = y0 - 2, y1 + 2
    lid_bottom = LID_TOP - t
    ledge_bottom = LID_TOP - 2 * t
    rib_bottom = lid_bottom - 16
    front_tabs = (x0 + 40, (x0 + x1) / 2, x1 - 40)
    side_tabs = (y0 + 40, y0 + 115, y1 - 115, y1 - 40)
    ledge_tabs = (y0 + 63, y0 + 133, y1 - 133, y1 - 63)
    side_x = (x0 + 4, x1 - 4 - t)
    rib_centers = (x0 + 68, x1 - 68)
    rib_tab_y = (y0 + 62, (y0 + y1) / 2, y1 - 62)
    bolt_y = y0 + 24
    bolt_x = (side_x[0] + 8, side_x[1] + t - 8)

    base = rounded_plate(BASE_WIDTH / 2, BASE_DEPTH / 2, BASE_WIDTH, BASE_DEPTH, 8)
    base_cuts = []
    min_foot_margin = 8.0
    for x, y in FOOT_CENTERS.values():
        half_width = FOOT_WIDTH / 2 + FOOT_CLEARANCE
        half_depth = FOOT_DEPTH / 2 + FOOT_CLEARANCE
        assert min(x - half_width, BASE_WIDTH - x - half_width,
                   y - half_depth, BASE_DEPTH - y - half_depth) >= min_foot_margin
        base_cuts.append(rounded_plate(
            x, y, 2 * half_width, 2 * half_depth, FOOT_RADIUS + FOOT_CLEARANCE, -1, t + 1
        ))
    for wall_y in (y0, y1 - t):
        base_cuts.extend(
            block(x - 10 - fit, x + 10 + fit, wall_y - fit, wall_y + t + fit, -1, t + 1)
            for x in front_tabs
        )
    for wall_x in side_x:
        base_cuts.extend(
            block(wall_x - fit, wall_x + t + fit, y - 11 - fit, y + 11 + fit, -1, t + 1)
            for y in side_tabs
        )
    base = base.cut(*base_cuts).clean()
    parts = {"01_base": Part("01_base", base, base)}

    joint_heights = (22.0, 48.0)
    for name, wall_y, front in (
        ("02_front_wall", y0, True),
        ("03_rear_wall", y1 - t, False),
    ):
        panel = block(x0, x1, t, lid_bottom)
        panel = panel.fuse(*(block(x - 10, x + 10, 0, t) for x in front_tabs))
        cuts = [
            block(x - fit, x + t + fit, z - 5 - fit, z + 5 + fit, -1, t + 1)
            for x in side_x for z in joint_heights
        ]
        if front:
            cuts.extend(
                block(x - 3.2, x + 3.2, rib_bottom - 1.2, lid_bottom + 1, -1, t + 1)
                for x in rib_centers
            )
        else:
            cuts.append(rounded_plate(x0 + 59, 43, 41, 22, 4, -1, t + 1))
            cuts.extend(slot(x1 - 74, z, 83, 5) for z in (25, 36, 47, 58))
        panel = panel.cut(*cuts).clean()
        parts[name] = Part(name, panel, upright(panel, wall_y))

    side = block(y0 + t, y1 - t, t, ledge_bottom)
    side = side.fuse(
        *(block(y - 11, y + 11, 0, t) for y in side_tabs),
        *(block(y - 11, y + 11, ledge_bottom, lid_bottom) for y in ledge_tabs),
        *(block(start, end, z - 5, z + 5) for z in joint_heights
          for start, end in ((y0, y0 + t), (y1 - t, y1))),
    ).clean()
    for name, wall_x in zip(("04_left_wall", "05_right_wall"), side_x):
        parts[name] = Part(name, side, upright(side, wall_x, side=True))

    for i, (name, wall_x, latch_x) in enumerate(zip(
        ("06_left_ledge", "07_right_ledge"), side_x, bolt_x
    )):
        rail_min = wall_x - (7 if i == 0 else 14.15)
        rail = block(rail_min, rail_min + 24, y0 + t, y1 - t)
        cuts = [
            block(wall_x - fit, wall_x + t + fit, y - 11 - fit, y + 11 + fit, -1, t + 1)
            for y in ledge_tabs
        ]
        cuts.append(round_hole(latch_x, bolt_y, 3.3))
        rail = rail.cut(*cuts).clean()
        parts[name] = Part(name, rail, rail.translate((0, 0, ledge_bottom)))

    lid = rounded_plate(
        (lid_x0 + lid_x1) / 2, (lid_y0 + lid_y1) / 2,
        lid_x1 - lid_x0, lid_y1 - lid_y0, 4,
    )
    lid_cuts = [slot((lid_x0 + lid_x1) / 2, y0 + 20, 46, 13)]
    lid_cuts.extend(slot(x, y, 38, 4.5) for x in (x0 + 43, x1 - 43)
                    for y in (y0 + 100, y1 - 100))
    lid_cuts.extend(round_hole(x, bolt_y, 3.3) for x in bolt_x)
    lid_cuts.extend(
        block(x - t / 2 - fit, x + t / 2 + fit, y - 10 - fit, y + 10 + fit, -1, t + 1)
        for x in rib_centers for y in rib_tab_y
    )
    lid = lid.cut(*lid_cuts).clean()
    parts["08_sliding_lid"] = Part("08_sliding_lid", lid, lid.translate((0, 0, lid_bottom)))

    rib = block(y0 + 16, y1 - 6, rib_bottom, lid_bottom)
    rib = rib.fuse(*(block(y - 10, y + 10, lid_bottom, LID_TOP) for y in rib_tab_y)).clean()
    for name, x in zip(("09_left_rib", "10_right_rib"), rib_centers):
        parts[name] = Part(name, rib, upright(rib, x - t / 2, side=True))

    # Bounding volumes of all moving pieces during straight forward extraction.
    sweeps = [block(lid_x0, lid_x1, lid_y0 - (lid_y1 - lid_y0), lid_y1, lid_bottom, LID_TOP)]
    sweeps.extend(
        block(x - t / 2, x + t / 2, lid_y0 - (lid_y1 - lid_y0),
              y1 - 6, rib_bottom, lid_bottom) for x in rib_centers
    )
    return parts, sweeps


def load_stands(directory):
    if directory is None:
        return {}
    shape_data = {}
    local_centers = {1: (-46, -27), 2: (-46, 27), 3: (46, 27), 4: (46, -27)}
    for number, (x, y) in FOOT_CENTERS.items():
        path, = directory.glob(f"{number:02d}_*.step")
        solid = cq.importers.importStep(str(path)).val()
        u, v = local_centers[number]
        part = solid.translate((-u, -v, 0)).rotate(ORIGIN, Z_AXIS, -90).translate((x, y, 0))
        shape_data[f"stand_{number}_reference"] = part
    return shape_data


def check_model(parts, stands, sweeps):
    all_parts = {**{name: part.installed for name, part in parts.items()}, **stands}
    for name, solid in all_parts.items():
        assert solid.isValid() and len(solid.Solids()) == 1, name
    components = list(all_parts.items())
    for i, (source, obj) in enumerate(components):
        for target, other in components[i + 1:]:
            volume = obj.intersect(other).Volume()
            assert volume < EPS, (source, target, volume)
    fixed = {name: obj for name, obj in all_parts.items()
             if not name.startswith(("08_", "09_", "10_"))}
    for index, sweep in enumerate(sweeps):
        for name, obj in fixed.items():
            volume = sweep.intersect(obj).Volume()
            assert volume < EPS, (f"lid travel {index}", name, volume)


def export_step(output, parts, stands):
    part_dir = output / "STEP_parts"
    part_dir.mkdir(exist_ok=True)
    colors = {
        "01": cq.Color(0.83, 0.68, 0.45),
        "08": cq.Color(0.90, 0.77, 0.57),
    }
    default_color = cq.Color(0.87, 0.72, 0.50)
    assembly = cq.Assembly(name="Plywood_platform")
    for name, part in parts.items():
        b = part.flat.BoundingBox()
        local = part.flat.translate((-b.xmin, -b.ymin, -b.zmin))
        local.exportStep(str(part_dir / f"{name}.step"))
        assembly.add(part.installed, name=name, color=colors.get(name[:2], default_color))
    assembly.export(str(output / "01_plywood_platform.step"))
    if stands:
        for name, solid in stands.items():
            assembly.add(solid, name=name, color=cq.Color(0.94, 0.95, 0.94))
        assembly.export(str(output / "02_platform_with_4_stands.step"))


def projected_wires(shape):
    planes = [f for f in shape.Faces()
              if abs(f.BoundingBox().zmin) < EPS and abs(f.BoundingBox().zmax) < EPS]
    face, = planes
    outer = face.outerWire()
    return outer, [w for w in face.Wires() if not w.isSame(outer)]


def add_wire(modelspace, wire, layer):
    explorer = BRepTools_WireExplorer(wire.wrapped)
    vertices = []
    while explorer.More():
        edge = cq.Edge(explorer.Current())
        point = cq.Vector(BRep_Tool.Pnt_s(explorer.CurrentVertex()))
        start, end = edge.startPoint(), edge.endPoint()
        if (point - start).Length > (point - end).Length:
            start, end = end, start
        bulge = 0.0
        if edge.geomType() == "CIRCLE":
            if (start - end).Length < EPS:
                modelspace.add_circle(edge.arcCenter().toTuple()[:2], edge.radius(),
                                      dxfattribs={"layer": layer})
                return
            mid = edge.positionAt(0.5)
            direction = (mid - start).cross(end - mid).z
            bulge = tan(edge.Length() / (4 * edge.radius()))
            if direction < 0:
                bulge = -bulge
        else:
            assert edge.geomType() == "LINE", edge.geomType()
        vertices.append((point.x, point.y, bulge))
        explorer.Next()
    modelspace.add_lwpolyline(vertices, format="xyb", close=True, dxfattribs={"layer": layer})


def export_dxf(output, parts):
    def side_by_side(items, x):
        result = []
        for name, angle in items:
            result.append((name, x, 5, angle))
            bounds = parts[name].flat.BoundingBox()
            width = bounds.ylen if angle == 90 else bounds.xlen
            x += width + 3
        return result

    nests = [
        [("01_base", 5, 5, 0), *side_by_side(
            [("02_front_wall", 90), ("03_rear_wall", 90)], BASE_WIDTH + 8
        )],
        [("08_sliding_lid", 5, 5, 0), *side_by_side(
            [("04_left_wall", 90), ("05_right_wall", 90), ("06_left_ledge", 0),
             ("07_right_ledge", 0), ("09_left_rib", 90), ("10_right_rib", 90)],
            parts["08_sliding_lid"].flat.BoundingBox().xlen + 10
        )],
    ]
    assert {name for sheet in nests for name, *_ in sheet} == parts.keys()
    for sheet_no, nest in enumerate(nests, start=1):
        doc = ezdxf.new("R2013", units=ezdxf.units.MM)
        doc.layers.new("01_CUT_INSIDE", dxfattribs={"color": 5})
        doc.layers.new("02_CUT_OUTSIDE", dxfattribs={"color": 1})
        modelspace = doc.modelspace()
        occupied = []
        print(f"Sheet {sheet_no}:")
        for name, x, y, angle in nest:
            part = parts[name].flat.rotate(ORIGIN, Z_AXIS, angle)
            b = part.BoundingBox()
            part = part.translate((x - b.xmin, y - b.ymin, 0))
            b = part.BoundingBox()
            assert (b.xmin >= 2 and b.ymin >= 2
                    and b.xmax <= SHEET_SIZE[0] - 2 and b.ymax <= SHEET_SIZE[1] - 2), name
            for other in occupied:
                assert (b.xmax + 2 <= other.xmin or other.xmax + 2 <= b.xmin
                        or b.ymax + 2 <= other.ymin or other.ymax + 2 <= b.ymin), name
            occupied.append(b)
            outer, holes = projected_wires(part)
            for hole in holes:
                add_wire(modelspace, hole, "01_CUT_INSIDE")
            add_wire(modelspace, outer, "02_CUT_OUTSIDE")
            print(f"  {name:18s} {b.xmin:6.1f}..{b.xmax:6.1f} / {b.ymin:6.1f}..{b.ymax:6.1f}")
        doc.saveas(str(output / f"laser_sheet_{sheet_no}_750x450.dxf"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("platform_output"))
    parser.add_argument("--reference-dir", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    parts, sweeps = make_parts()
    stands = load_stands(args.reference_dir)
    check_model(parts, stands, sweeps)
    export_step(args.out, parts, stands)
    export_dxf(args.out, parts)


if __name__ == "__main__":
    main()
