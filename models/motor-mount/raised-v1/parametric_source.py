from pathlib import Path
import sys, json, math
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '.cad_deps'))
import cadquery as cq
import trimesh
import numpy as np

OUT = ROOT
OUT.mkdir(parents=True, exist_ok=True)
INTERNAL = ROOT / '_build'
INTERNAL.mkdir(exist_ok=True)
P = {
    'status': 'LAYOUT PROTOTYPE - final motor height and plate fit unverified',
    'units': 'mm',
    'motor_axis_x': 31.15,
    'motor_axis_y': 0.0,
    'motor_face_height': 32.0,
    'motor_body_width': 42.3,
    'motor_body_length': 34.0,
    'motor_hole_pitch': 31.0,
    'motor_hole_diameter': 3.4,
    'boss_clearance_diameter': 22.6,
    'shaft_diameter_reference': 5.0,
    'shaft_projection_reference': 20.0,
    'top_plate_thickness': 6.0,
    'base_thickness': 6.0,
    'wall_thickness': 8.0,
    'plate_width_x': 52.0,
    'plate_width_y': 62.0,
    'base_anchors': [[-15.0, 36.0], [-15.0, -36.0], [45.0, 0.0]],
    'anchor_slot_width': 10.4,
    'anchor_slot_length': 16.4,
    'bridge_screw_centers': [[22.15, 27.0], [48.15, 27.0], [22.15, -27.0], [48.15, -27.0]],
    'bridge_screw_diameter': 4.5,
    'nut_width': 7.2,
    'nut_height': 3.5,
    'reference_tab_height': 20.0,
    'reference_tab_width_y': 38.0,
}
config = OUT / 'parameters.json'
if config.exists():
    P.update(json.loads(config.read_text(encoding='utf-8')))
config.write_text(json.dumps(P, ensure_ascii=False, indent=2), encoding='utf-8')

def box(x,y,z,dx,dy,dz):
    return cq.Workplane('XY').box(dx,dy,dz,centered=(True,True,False)).translate((x,y,z))

def capsule(a,b,w,h,z=0):
    dx,dy=b[0]-a[0],b[1]-a[1]
    length=math.hypot(dx,dy)+w
    angle=math.degrees(math.atan2(dy,dx))
    return cq.Workplane('XY').center((a[0]+b[0])/2,(a[1]+b[1])/2).slot2D(length,w,angle).extrude(h).translate((0,0,z))

def cyl(x,y,z,d,h):
    return cq.Workplane('XY').center(x,y).circle(d/2).extrude(h).translate((0,0,z))

H=P['motor_face_height']; bt=P['base_thickness']; tt=P['top_plate_thickness']
mx=P['motor_axis_x']; my=P['motor_axis_y']; topz=H-tt
assert topz>bt+8, 'This bridge needs motor face height >20 mm; do not force low height without redesign.'

# A U-shaped footprint avoids the upright tab and leaves the existing hole open.
base=None
for s in [-1,1]:
    rail=box(mx,s*27,0,52,10,bt)
    rear=capsule((-15,s*36),(mx-20,s*27),20,bt)
    diagonal=capsule((mx+20,s*27),(45,0),12,bt)
    arm=rail.union(rear).union(diagonal)
    base=arm if base is None else base.union(arm)
base=base.union(cyl(45,0,0,22,bt))
footprint=base

for x,y in P['base_anchors']:
    # Longitudinal slots cover photo-derived uncertainty in the 72 mm pitch.
    angle=90 if y else 0
    cut=cq.Workplane('XY').center(x,y).slot2D(P['anchor_slot_length'],P['anchor_slot_width'],angle).extrude(bt+2).translate((0,0,-1))
    base=base.cut(cut)
    footprint=footprint.cut(cut)

for x,y in P['bridge_screw_centers']:
    # Separate posts leave the two diagonal belt approaches open.
    base=base.union(box(x,y,bt,12,P['wall_thickness'],topz-bt))

# Side-loading M4 nut pockets; top deck is removable for shaft/pulley installation.
nut_z=topz-7.0
for x,y in P['bridge_screw_centers']:
    base=base.cut(cyl(x,y,bt,4.5,topz-bt+1))
    # Rectangular nut tunnel: the flats of a hex nut resist rotation on the x walls.
    sy=1 if y>0 else -1
    base=base.cut(box(x,sy*29.0,nut_z,P['nut_width'],12.0,P['nut_height']))

top=box(mx,my,topz,P['plate_width_x'],P['plate_width_y'],tt).edges('|Z').fillet(2)
top=top.cut(cyl(mx,my,topz-1,P['boss_clearance_diameter'],tt+2))
for sx in [-1,1]:
    for sy in [-1,1]:
        top=top.cut(cyl(mx+sx*P['motor_hole_pitch']/2,my+sy*P['motor_hole_pitch']/2,topz-1,P['motor_hole_diameter'],tt+2))
for x,y in P['bridge_screw_centers']:
    top=top.cut(cyl(x,y,topz-1,P['bridge_screw_diameter'],tt+2))

# Two independent 5 mm side spacers, inserted between bridge and top plate.
shim=box(mx,27,0,52,8,5).edges('|Z').fillet(1)
for x,y in P['bridge_screw_centers'][:2]:
    shim=shim.cut(cyl(x,y,-1,4.5,7))

# A low-cost footprint check, not a structural substitute for the base.
gauge=footprint.intersect(box(10,0,0,160,140,1.2))

motor=box(mx,my,H,P['motor_body_width'],P['motor_body_width'],P['motor_body_length']).edges('|Z').fillet(3)
motor=motor.union(cyl(mx,my,H-2,22,2))
shaft=cyl(mx,my,H-P['shaft_projection_reference'],5,P['shaft_projection_reference'])
motor=motor.union(shaft)
pulley=cyl(mx,my,H-18,16,1).union(cyl(mx,my,H-17,12.7,7)).union(cyl(mx,my,H-10,16,1))

parts={'01_bridge_base':base,'02_motor_plate':top,'03_spacer_5mm_print_2':shim,'04_footprint_gauge':gauge}
report={'parameters':P,'parts':{},'geometry_checks':{}}
for name,part in parts.items():
    shape=part.val(); assert shape.isValid(),name+' invalid solid'
    assert len(part.solids().vals())==1,name+' must be one connected solid'
    printpart=part
    bb=shape.BoundingBox()
    printpart=part.translate((-bb.xmin,-bb.ymin,-bb.zmin))
    cq.exporters.export(part,str(OUT/(name+'.step')))
    cq.exporters.export(printpart,str(OUT/(name+'.stl')),tolerance=0.035,angularTolerance=0.08)
    reloaded=cq.importers.importStep(str(OUT/(name+'.step')))
    assert reloaded.val().isValid()
    mesh=trimesh.load_mesh(OUT/(name+'.stl'))
    assert mesh.is_watertight and mesh.is_winding_consistent,name+' non watertight'
    assert mesh.body_count==1,name+' disconnected mesh'
    report['parts'][name]={'valid_brep':True,'solids':1,'watertight_stl':True,'volume_mm3':round(shape.Volume(),2),'dimensions_mm':[round(bb.xlen,3),round(bb.ylen,3),round(bb.zlen,3)],'stl_faces':len(mesh.faces)}

assembly=cq.Assembly(name='Motor_mount_LAYOUT_NOT_FINAL')
assembly.add(base,name='Printed_bridge',color=cq.Color(0.12,0.35,0.43))
assembly.add(top,name='Printed_motor_plate',color=cq.Color(0.23,0.68,0.69))
assembly.add(motor,name='Motor_REFERENCE_NOT_FOR_PRINT',color=cq.Color(0.25,0.25,0.28))
assembly.add(pulley,name='Pulley_REFERENCE_NOT_FOR_PRINT',color=cq.Color(0.82,0.59,0.21))
assembly.export(str(OUT/'00_layout_reference.step'))
joint=cq.Compound.makeCompound([base.val(),top.val()])
cq.exporters.export(joint,str(OUT/'mount_assembly.step'))
for name,part in [('motor_reference',motor),('pulley_reference',pulley)]:
    cq.exporters.export(part,str(INTERNAL/(name+'.stl')),tolerance=0.06,angularTolerance=0.1)

report['geometry_checks']['base_top_intersection_mm3']=base.intersect(top).val().Volume() if base.intersect(top).vals() else 0
report['geometry_checks']['mount_motor_interference_mm3']=sum((p.intersect(motor).val().Volume() if p.intersect(motor).vals() else 0) for p in [base,top])
report['geometry_checks']['mount_pulley_interference_mm3']=sum((p.intersect(pulley).val().Volume() if p.intersect(pulley).vals() else 0) for p in [base,top])
report['geometry_checks']['shaft_tip_above_plate_mm']=H-P['shaft_projection_reference']
report['geometry_checks']['tab_top_to_top_plate_bottom_reference_mm']=topz-P['reference_tab_height']
report['geometry_checks']['reference_diagonal_belt_paths']={}
for sign in [-1,1]:
    a=np.array([mx,my]); b=np.array([-15.,sign*36.])
    d=(b-a)/np.linalg.norm(b-a); n=np.array([-d[1],d[0]])
    for tangent in [-1,1]:
        start=a+tangent*7.0*n; end=b+tangent*7.0*n
        band=capsule(start,end,1.5,7,H-17)
        overlap=base.intersect(band)
        vol=overlap.val().Volume() if overlap.vals() else 0
        report['geometry_checks']['reference_diagonal_belt_paths'][str((sign,tangent))]=round(vol,6)
report['unverified']=['Actual plate, upright tab and rail geometry','Belt plane and pulley position','Existing roller bolt dimensions, length and spacer stack','Exact motor variant and mounting thread depth','Strength, temperature and loaded operation','Opening in SOLIDWORKS itself not tested']
(OUT/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))

# Preserve assembly-space STL for neutral, dimensionally consistent rendering.
for name,part in [('base_assembly',base),('top_assembly',top)]:
    cq.exporters.export(part,str(INTERNAL/(name+'.stl')),tolerance=0.06,angularTolerance=0.1)
