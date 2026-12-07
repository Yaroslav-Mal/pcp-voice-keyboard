"""Parametric draft corner stand. Units: mm. Requires cadquery 2.7.
Edit parameters.json and run: python build_stand.py
The STEP is a solid for CAD import, not a native SolidWorks feature tree.
"""
from pathlib import Path
import json
import cadquery as cq

ROOT = Path(__file__).resolve().parent
p = json.loads((ROOT / 'parameters.json').read_text())
W = p['profile_width_mm'] + p['total_fit_clearance_mm']
wall = p['outer_wall_mm']
top = p['head_size_mm']
floor = p['seat_floor_mm']
H = p['frame_underside_height_mm']
depth = p['socket_depth_mm']
base = p['base_size_mm']
bt = p['base_thickness_mm']
col = p['column_size_mm']
stand_name = f"stand_DRAFT_H{H:g}_W{p['profile_width_mm']:g}"
coupon_name = f"socket_fit_test_W{p['profile_width_mm']:g}"
flare = (top-col)/2
lo = -top/2 + wall
assert W + 2*wall < top
assert H-floor-flare > bt
assert base > top

def box(x,y,z,dx,dy,dz):
    return cq.Workplane('XY').box(dx,dy,dz,centered=(False,False,False)).translate((x,y,z))

def cradle(seat_z):
    head = box(-top/2,-top/2,seat_z-floor,top,top,floor+depth)
    # Two open-ended perpendicular channels, with a closed supporting floor.
    cavity = box(lo,lo,seat_z,top,W,depth+1).union(box(lo,lo,seat_z,W,top,depth+1))
    return head.cut(cavity).clean()

def stand():
    foot = cq.Workplane('XY').rect(base,base).extrude(bt).edges('|Z').fillet(p['base_corner_radius_mm'])
    shaft = box(-col/2,-col/2,bt,col,col,H-floor-bt)
    transition = (cq.Workplane('XY').workplane(offset=H-floor-flare)
                  .rect(col,col).workplane(offset=flare).rect(top,top).loft())
    rib = (cq.Workplane('XZ').polyline([(col/2-1,bt-1),(base/2-5,bt-1),
                                     (col/2-1,p['gusset_top_mm'])]).close()
           .extrude(p['gusset_thickness_mm']/2,both=True))
    obj = foot.union(shaft).union(transition).union(cradle(H))
    for a in (0,90,180,270):
        obj = obj.union(rib.rotate((0,0,0),(0,0,1),a))
    return obj.clean()

def export(solid,name):
    assert solid.val().isValid(), name
    assert len(solid.solids().vals()) == 1, name
    cq.exporters.export(solid,str(ROOT/(name+'.step')))
    cq.exporters.export(solid,str(ROOT/(name+'.stl')),tolerance=0.06,angularTolerance=0.12)

if __name__ == '__main__':
    result = stand()
    coupon = cradle(floor)
    export(result,stand_name)
    export(coupon,coupon_name)
    # Nominal intersecting frame members; check clearance in the insertion zone.
    gap = p['total_fit_clearance_mm']/2
    pw = p['profile_width_mm']
    nominal = box(lo+gap,lo+gap,H+0.01,top,pw,20).union(box(lo+gap,lo+gap,H+0.01,pw,top,20))
    interference = result.intersect(nominal).val().Volume()
    assert interference < 1e-6, interference
    # Independent STEP import validates the actual exported file.
    imported = cq.importers.importStep(str(ROOT/(stand_name+'.step')))
    assert imported.val().isValid() and len(imported.solids().vals()) == 1
    assert abs(imported.val().Volume()-result.val().Volume()) < 0.01
    b = result.val().BoundingBox()
    checks = {'cad_valid':True,'solid_count':1,'step_roundtrip_valid':True,
              'nominal_frame_interference_mm3':interference,
              'bounding_box_mm':[b.xlen,b.ylen,b.zlen],
              'solid_volume_cm3':result.val().Volume()/1000,
              'note':'Geometry checks only. Physical fit, load capacity and stability are unverified.'}
    (ROOT/'geometry_checks.json').write_text(json.dumps(checks,indent=2))
    print(json.dumps(checks,indent=2))
