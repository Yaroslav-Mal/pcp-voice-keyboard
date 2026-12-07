from pathlib import Path
import sys,json,math
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.cad_deps'))
import cadquery as cq
import trimesh
OUT=ROOT
WORK=ROOT/'_build'
OUT.mkdir(exist_ok=True,parents=True);WORK.mkdir(exist_ok=True,parents=True)
P={'revision':'V2 - LEFT of datum, motor face directly on metal, H=0',
   'units':'mm','motor_width':42.3,'motor_length':34.0,'gap_to_blue_line':10.0,
   'motor_face_z':0.0,'cavity_width':43.3,'outer_x':58.0,'outer_y':62.0,
   'base_thickness':6.0,'post_top_z':30.0,'cap_thickness':6.0,
   'post_offset_x':20.0,'post_offset_y':26.5,'nut_z':8.0,'nut_width':7.2,'nut_height':3.5,
   'anchor_centers':[[-15.0,36.0],[-15.0,-36.0]],'anchor_slot_width':10.4,'anchor_slot_length':16.4,
   'pulley_center_from_motor_face_reference':16.0,'shaft_length_reference':20.0}
if (OUT/'parameters.json').exists():P.update(json.loads((OUT/'parameters.json').read_text()))
mx=-(P['gap_to_blue_line']+P['motor_width']/2)
P['motor_center_x']=mx
(OUT/'parameters.json').write_text(json.dumps(P,indent=2),encoding='utf-8')
def box(x,y,z,dx,dy,dz):return cq.Workplane('XY').box(dx,dy,dz,centered=(True,True,False)).translate((x,y,z))
def cyl(x,y,z,d,h):return cq.Workplane('XY').circle(d/2).extrude(h).translate((x,y,z))
def capsule(a,b,w,h,z=0):
    d=math.dist(a,b);ang=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
    return cq.Workplane('XY').slot2D(d+w,w,ang).extrude(h).translate(((a[0]+b[0])/2,(a[1]+b[1])/2,z))
def vol_intersection(a,b):
    s=a.intersect(b);return s.val().Volume() if s.vals() else 0
bt=P['base_thickness']; B=P['motor_length']; C=P['cap_thickness']
posts=[(mx+sx*P['post_offset_x'],sy*P['post_offset_y']) for sy in [-1,1] for sx in [-1,1]]
# No floor or flange under the motor. Its original shaft-side metal face is at z=0.
base=box(mx,0,0,P['outer_x'],P['outer_y'],bt).edges('|Z').fillet(2)
base=base.cut(box(mx,0,-1,P['cavity_width'],P['cavity_width'],bt+2))
for x,y in P['anchor_centers']:
    sy=1 if y>0 else -1
    base=base.union(capsule((x,sy*26),(x,y),22,bt))
    slot=cq.Workplane('XY').slot2D(P['anchor_slot_length'],P['anchor_slot_width'],90).extrude(bt+2).translate((x,y,-1))
    base=base.cut(slot)
base=base.cut(box(mx,0,-1,P['cavity_width'],P['cavity_width'],bt+2))
gauge=base.intersect(box(mx,0,0,160,160,1.2))
for x,y in posts:
    base=base.union(box(x,y,bt,12,8,P['post_top_z']-bt))
    base=base.cut(cyl(x,y,3,4.5,P['post_top_z']-2))
    sy=1 if y>0 else -1
    base=base.cut(box(x,y+sy*2,P['nut_z'],P['nut_width'],12,P['nut_height']))

cap=box(mx,0,B,P['outer_x'],P['outer_y'],C).edges('|Z').fillet(2)
cap=cap.cut(box(mx,0,B-1,30,30,C+2).edges('|Z').fillet(2))
# Access for wiring on the outboard (-X) side of the motor.
cap=cap.cut(box(mx-23,0,B-1,18,14,C+2))
for x,y in posts:cap=cap.cut(cyl(x,y,B-1,4.5,C+2))
# Clearance for the existing rear cover screw heads; no need to disassemble motor.
for sx in [-1,1]:
    for sy in [-1,1]:
        cap=cap.cut(cyl(mx+sx*15.5,sy*15.5,B-.1,7,2.1))

# Flat removable packing strips for snug side fit, not underneath the motor.
shim=box(0,0,0,20,6,.4)
parts={'01_floorless_cradle':base,'02_rear_hold_down':cap,'03_side_shim_0p4mm':shim,'04_fit_gauge':gauge}
report={'revision':P['revision'],'parameters':P,'parts':{},'checks':{}}
for name,part in parts.items():
    shape=part.val();assert shape.isValid() and len(part.solids().vals())==1,name
    bb=shape.BoundingBox()
    cq.exporters.export(part,str(OUT/(name+'.step')))
    cq.exporters.export(part.translate((-bb.xmin,-bb.ymin,-bb.zmin)),str(OUT/(name+'.stl')),tolerance=.035,angularTolerance=.08)
    re=cq.importers.importStep(str(OUT/(name+'.step')))
    assert re.val().isValid() and len(re.solids().vals())==1
    mesh=trimesh.load_mesh(OUT/(name+'.stl'))
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.body_count==1
    report['parts'][name]={'valid_step':True,'watertight_stl':True,'solids':1,'volume_mm3':round(shape.Volume(),2),'bounds_mm':[round(bb.xlen,2),round(bb.ylen,2),round(bb.zlen,2)]}

front=box(mx,0,0,P['motor_width'],P['motor_width'],7).edges('|Z').fillet(3)
front=front.union(cyl(mx,0,-2,22,2))
body=box(mx,0,7,P['motor_width'],P['motor_width'],B-14).edges('|Z').fillet(3)
rear=box(mx,0,B-7,P['motor_width'],P['motor_width'],7).edges('|Z').fillet(3)
shaft=cyl(mx,0,-P['shaft_length_reference'],5,P['shaft_length_reference'])
motor=front.union(body).union(rear).union(shaft)
pulley=cyl(mx,0,-20.5,16,1).union(cyl(mx,0,-19.5,12.7,7)).union(cyl(mx,0,-12.5,16,1))
report['checks']['motor_face_z_mm']=0.0
report['checks']['right_body_edge_x_mm']=mx+P['motor_width']/2
report['checks']['added_material_below_motor_face_mm3']=vol_intersection(base,box(mx,0,-7,42.3,42.3,7))
report['checks']['base_motor_intersection_mm3']=vol_intersection(base,motor)
report['checks']['cap_motor_intersection_mm3']=vol_intersection(cap,motor)
report['checks']['mount_pulley_intersection_mm3']=vol_intersection(base,pulley)+vol_intersection(cap,pulley)
report['checks']['cap_to_post_gap_mm']=B-P['post_top_z']
report['checks']['M4x35_tip_z_without_washer_mm']=B+C-35
report['checks']['screw_reaches_nut_bottom']=B+C-35<P['nut_z']
assert report['checks']['M4x35_tip_z_without_washer_mm']>3
assert report['checks']['screw_reaches_nut_bottom']
for k in ['base_motor_intersection_mm3','cap_motor_intersection_mm3','mount_pulley_intersection_mm3','added_material_below_motor_face_mm3']:assert abs(report['checks'][k])<1e-5,k
report['limits']=['H=0 is based on user-confirmed physical alignment, not a measurement of wheel height.',
'Anchor coordinates remain photo estimates; check with fit gauge.',
'Existing plate and opening below motor remain unmeasured; old black unit must not obstruct installation.',
'Ordinary belt loops around guide V wheels collide with profile/contact regions; drivetrain path not solved.',
'No strength/temperature/load test and no direct SOLIDWORKS application test.']
(OUT/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
mount=cq.Compound.makeCompound([base.val(),cap.val()])
cq.exporters.export(mount,str(OUT/'mount_v2_flush.step'))
assembly=cq.Assembly(name='V2_motor_LEFT_FLUSH_user_alignment')
render_parts={}
for name,obj,col in [('cradle',base,(.12,.46,.52)),('hold_down',cap,(.24,.7,.68)),('motor_front',front,(.65,.68,.7)),('motor_body',body,(.12,.13,.15)),('motor_rear',rear,(.65,.68,.7)),('shaft',shaft,(.7,.7,.7)),('pulley',pulley,(.7,.48,.18))]:
    assembly.add(obj,name=name,color=cq.Color(*col))
    cq.exporters.export(obj,str(WORK/(name+'.stl')),tolerance=.06,angularTolerance=.12)
    render_parts[name]={'path':str(WORK/(name+'.stl')),'color':col}
for i,(x,y) in enumerate(posts):
    screw=cyl(x,y,B+C-35,4,35).union(cyl(x,y,B+C,7,3))
    assembly.add(screw,name=f'M4x35_reference_{i}',color=cq.Color(.5,.52,.54))
    cq.exporters.export(screw,str(WORK/f'screw_{i}.stl'),tolerance=.07,angularTolerance=.15)
    render_parts[f'screw_{i}']={'path':str(WORK/f'screw_{i}.stl'),'color':[.5,.52,.54]}
assembly.export(str(OUT/'00_assembly_reference.step'))
(WORK/'render_parts.json').write_text(json.dumps(render_parts))
print(json.dumps(report,indent=2))
