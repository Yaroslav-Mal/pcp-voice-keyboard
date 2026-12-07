"""Parametric CAD, millimetres. Run from any cwd; STEP files use assembly coordinates.
Requires CadQuery 2.8 and trimesh. Reference hardware is NOT for printing.
"""
from pathlib import Path
import os, sys, json, math
OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
WORK = OUT / '_build'
WORK.mkdir(parents=True, exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR', str(WORK / 'mpl_cache'))
os.environ.setdefault('XDG_CACHE_HOME', str(WORK / 'cache'))
sys.path.insert(0, str(ROOT / '.cad_deps'))
print('Loading CAD libraries...', flush=True)
import cadquery as cq
import trimesh

DEFAULT = {
 'units':'mm', 'revision':'V2 rearward 9 mm, boss clearance, narrowed and relieved mounting base',
 'mount_hole_outer_span_measured':19.37, 'mount_hole_diameter_measured':5.32,
 'table_below_mount_measured':150.0,
 'keyboard_height_assumed':25.0, 'raised_tip_gap':1.0,
 'motor_width_reference':42.3, 'motor_body_length_reference':34.0,
 'motor_mount_pitch_assumed':31.0, 'motor_shaft_diameter_assumed':5.0,
 'motor_shaft_length_assumed':20.0, 'motor_boss_diameter_assumed':22.0,
 'motor_axis_z':35.0, 'motor_flange_thickness':6.0,
 'base_width':50.0, 'base_y_min':-34.0, 'base_y_max':6.0,
 'mount_hole_row_y':-25.0, 'old_mount_hole_row_y':-16.0,
 'mount_boss_clearance_diameter':6.0, 'mount_entry_diameter':7.2, 'mount_entry_depth':1.0,
 'base_tongue_width':26.0, 'tongue_flare_start_y':-8.0,
 'wheel_relief_center_x':19.0, 'wheel_relief_center_y':-14.0,
 'wheel_relief_radius':10.5, 'wheel_relief_height':14.0,
 'wheel_head_proxy_radius':6.5, 'wheel_head_proxy_height':13.0,
 'cam_radius':14.0, 'eccentricity':2.5, 'cam_front_y':24.0,
 'cam_thickness':8.0, 'hub_rear_y':7.0, 'shaft_bore_clearance':0.2,
 'plunger_side':12.0, 'guide_total_clearance':0.6, 'plunger_axis_y':23.0,
 'upper_guide_bottom_z':-16.0, 'lower_guide_bottom_z':-84.0,
 'guide_height':12.0, 'plunger_bottom_z':-96.0,
 'pad_width':32.0, 'pad_depth':12.0, 'pad_thickness':6.0,
 'tip_bolt_length':50.0, 'tip_bolt_diameter':5.0,
 'tip_cap_height':6.0, 'tip_cap_outer_diameter':13.0,
 'tip_keyboard_height_range':[15.0,40.0],
 'spring_free_length_target':22.0, 'spring_max_solid_height':11.5,
 'spring_inner_diameter_min':18.0, 'spring_outer_diameter_max':22.0,
 'spring_reference_wire':1.0, 'spring_reference_mean_diameter':21.0,
 'spring_reference_turns':7.0
}
param_path = OUT / 'parameters.json'
P = DEFAULT.copy()
if param_path.exists(): P.update(json.loads(param_path.read_text(encoding='utf-8')))
param_path.write_text(json.dumps(P, ensure_ascii=False, indent=2), encoding='utf-8')
assert 15 <= P['keyboard_height_assumed'] <= 40
H=P['motor_axis_z']; e=P['eccentricity']; R=P['cam_radius']; py=P['plunger_axis_y']
pad_top=H+e-R; pad_bottom=pad_top-P['pad_thickness']; collar_bottom=pad_bottom-3
pitch=P['mount_hole_outer_span_measured']-P['mount_hole_diameter_measured']
guide_side=P['plunger_side']+P['guide_total_clearance']
upper_top=P['upper_guide_bottom_z']+P['guide_height']
key_z=-P['table_below_mount_measured']+P['keyboard_height_assumed']
tip_z=key_z+P['raised_tip_gap']; bolt_top=tip_z+P['tip_cap_height']

def box(x,y,z,dx,dy,dz):
    return cq.Workplane('XY').box(dx,dy,dz,centered=(True,True,False)).translate((x,y,z))
def cz(x,y,z,r,h): return cq.Workplane('XY').circle(r).extrude(h).translate((x,y,z))
def cy(x,y,z,r,h):
    return cq.Workplane(cq.Plane(origin=(x,y,z),xDir=(1,0,0),normal=(0,1,0))).circle(r).extrude(h)
def hexz(x,y,z,af,h):
    return cq.Workplane('XY').polygon(6,af/math.cos(math.pi/6)).extrude(h).translate((x,y,z))
def ivol(a,b):
    q=a.intersect(b)
    return sum(s.Volume() for s in q.solids().vals())
def rotate_cam(obj,theta): return obj.rotate((0,0,H),(0,1,H),theta)
def stroke(theta): return e*(1-math.cos(math.radians(theta)))
def min_dist(a,b): return a.val().distance(b.val())

print('Building bracket...', flush=True)
half=P['base_tongue_width']/2; fullhalf=P['base_width']/2
# Narrow rear tongue instead of the old 50 mm wide pad; flares only beside flange.
base=cq.Workplane('XY').polyline([
    (-half,P['base_y_min']),(half,P['base_y_min']),
    (half,P['tongue_flare_start_y']),(fullhalf,0),(fullhalf,P['base_y_max']),
    (-fullhalf,P['base_y_max']),(-fullhalf,0),(-half,P['tongue_flare_start_y'])
]).close().extrude(6)
for x in [-pitch/2,pitch/2]:
    base=base.cut(cz(x,P['mount_hole_row_y'],-1,P['mount_boss_clearance_diameter']/2,8))
    # Underside funnel eases seating on raised steel bosses, not just bolt clearance.
    funnel=(cq.Workplane('XY').circle(P['mount_entry_diameter']/2)
        .workplane(offset=P['mount_entry_depth']).circle(P['mount_boss_clearance_diameter']/2)
        .loft().translate((x,P['mount_hole_row_y'],0)))
    base=base.cut(funnel)
for x in [-P['wheel_relief_center_x'],P['wheel_relief_center_x']]:
    base=base.cut(cz(x,P['wheel_relief_center_y'],-1,P['wheel_relief_radius'],P['wheel_relief_height']+2))
flange=box(0,3,6,50,6,56)
flange=flange.cut(cy(0,-1,H,P['motor_boss_diameter_assumed']/2+.5,8))
for x in [-P['motor_mount_pitch_assumed']/2,P['motor_mount_pitch_assumed']/2]:
    for z in [H-P['motor_mount_pitch_assumed']/2,H+P['motor_mount_pitch_assumed']/2]:
        flange=flange.cut(cy(x,-1,z,1.7,8))
body=base.union(flange)
# Short flank ribs avoid the wheel-head region; the low central rib is below motor.
for x in [-24,22]:
    rib=cq.Workplane('YZ').polyline([(-3,6),(1,6),(1,27)]).close().extrude(2).translate((x,0,0))
    body=body.union(rib)
central_rib=cq.Workplane('YZ').polyline([(-20,6),(1,6),(1,13)]).close().extrude(16).translate((-8,0,0))
body=body.union(central_rib)
low=P['lower_guide_bottom_z']
body=body.union(box(0,7,low,28,8,6-low))
for x in [-12,12]:
    body=body.union(box(x,12,low,4,10,6-low))
for z in [P['upper_guide_bottom_z'],low]:
    guide=box(0,22.5,z,34,27,P['guide_height'])
    guide=guide.cut(box(0,py,z-1,guide_side,guide_side,P['guide_height']+2))
    # Entrance lead-ins, without changing the working clearance.
    for zz,ss in [(z,guide_side+.8),(z+P['guide_height']-.6,guide_side+.8)]:
        guide=guide.cut(box(0,py,zz,ss,ss,.6))
    body=body.union(guide)
body=body.clean()

print('Building integral finger and eccentric...', flush=True)
finger=box(0,py,P['plunger_bottom_z'],P['plunger_side'],P['plunger_side'],pad_bottom-P['plunger_bottom_z']+1)
finger=finger.union(cz(0,py,collar_bottom,12,4))
finger=finger.union(box(0,py,pad_bottom,P['pad_width'],P['pad_depth'],P['pad_thickness']))
# M5 full-thread bolt through central clearance; captive nut inserted from the front.
finger=finger.cut(cz(0,py,P['plunger_bottom_z']-1,2.75,51))
nut_floor=-90.0; nut_af=8.3; nut_h=4.6
nut_slot=box(0,py+5,nut_floor,nut_af,17,nut_h)
# Slot clamps nut across its flats; a 1.2 mm back wall is preserved.
nut_slot=box(0,py+3.1,nut_floor,8.3,15.8,nut_h)
finger=finger.cut(nut_slot).clean()
cam_y=P['cam_front_y']-P['cam_thickness']
cam=cy(0,cam_y,H+e,R,P['cam_thickness'])
hub=box(0,(P['hub_rear_y']+cam_y)/2,H-8,20,cam_y-P['hub_rear_y'],16)
cam=cam.union(hub)
cam=cam.cut(cy(0,P['hub_rear_y']-1,H,(P['motor_shaft_diameter_assumed']+P['shaft_bore_clearance'])/2,P['cam_front_y']-P['hub_rear_y']+2))
# Clamp split only in hub, leaving circular contact rim uninterrupted.
cam=cam.cut(box(6.5,(P['hub_rear_y']+cam_y)/2,H-.5,13,cam_y-P['hub_rear_y'],1))
clamp_y=(P['hub_rear_y']+cam_y)/2
cam=cam.cut(cz(6.5,clamp_y,H-9,1.7,18))
cam=cam.cut(hexz(6.5,clamp_y,H+5.3,5.8,3))
cam=cam.clean()

# Optional TPU cap grips M5 hex-head; no upper wear pad exists.
cap=cz(0,py,tip_z,P['tip_cap_outer_diameter']/2,P['tip_cap_height'])
cap=cap.cut(hexz(0,py,tip_z+2.4,8.2,P['tip_cap_height']))
# Thin footprint template uses the exact two slotted positions of this bracket.
gauge=base.intersect(box(0,-14,0,60,50,1.2))
# Cheap guide + shaft-bore fit coupon, one solid.
coupon=box(0,0,0,58,24,6)
coupon=coupon.cut(box(-13,0,-1,guide_side,guide_side,8))
for x,d in [(3,5.1),(13,5.2),(23,5.3)]:
    coupon=coupon.cut(cz(x,0,-1,d/2,8))

parts={'01_body':body,'02_finger_integral':finger,'03_eccentric_clamp':cam,
       '04_soft_tip_TPU_optional':cap,'05_mount_template':gauge,'06_fit_coupon':coupon}
report={'units':'mm','parameters':P,'derived':{
 'mount_pitch':pitch,'key_top_z_nominal':key_z,'raised_tip_z_nominal':tip_z,
 'full_cam_stroke':2*e,'pad_top_z_home':pad_top,'finger_printed_length':pad_top-P['plunger_bottom_z'],
 'guide_center_spacing':P['upper_guide_bottom_z']-low,
 'spring_installed_length_home':collar_bottom-upper_top,
 'spring_installed_length_pressed':collar_bottom-upper_top-2*e,
 'nominal_tip_bolt_head_top_z':bolt_top,
 'tip_adjustment_key_distance_range':[110,135],
 'mount_hole_row_y':P['mount_hole_row_y'],
 'mount_hole_shift_y':P['mount_hole_row_y']-P['old_mount_hole_row_y'],
 'boss_radial_clearance':(P['mount_boss_clearance_diameter']-P['mount_hole_diameter_measured'])/2,
 'mount_hole_centers_xy':[[-pitch/2,P['mount_hole_row_y']],[pitch/2,P['mount_hole_row_y']]],
 'rear_edge_to_hole_center':P['mount_hole_row_y']-P['base_y_min']},
 'parts':{},'motion':[],'limitations':[
 'Carriage hole pitch and diameter, and 150 mm table offset come from user measurements.',
 'Keyboard height 25 mm is a placeholder; adjustable tip accommodates 15..40 mm keyboard height with 1 mm initial gap.',
 'Motor body dimensions reused from earlier CAD; motor pattern, shaft, boss and shaft length require physical confirmation.',
 'Hole row shifted rearward 9 mm from V1 following user instruction; no new absolute plate-edge measurement was provided.',
 'Raised bosses measured outside span 19.37 mm, diameter 5.32 mm; through holes 6.0 mm with 7.2 mm underside entrance.',
 'Wheel-head proxy locations and sizes are conservative estimates from photos, not measured dimensions. Real carriage fit still needs confirmation.',
 'Boss height, internal thread, actual wheel hardware and plate thickness remain unmeasured.',
 'Motion checks cover nominal rigid CAD solids; spring friction, wear, load, printed tolerances and clamp grip are untested.',
 'No sensor. Manual initialization is required; spring is not a guaranteed power-off retraction.',
 'STEP exchange solids are not native SolidWorks feature trees; not opened in SolidWorks here.'
 ]}

def print_orientation(name,p):
    if name=='01_body': p=p.rotate((0,0,0),(0,1,0),90)
    elif name=='02_finger_integral': p=p.rotate((0,0,0),(1,0,0),180)
    elif name=='03_eccentric_clamp': p=p.rotate((0,0,0),(1,0,0),90)
    b=p.val().BoundingBox()
    return p.translate((-b.xmin,-b.ymin,-b.zmin))

for name,p in parts.items():
    print('Export',name,flush=True)
    assert p.val().isValid() and len(p.solids().vals())==1,name
    cq.exporters.export(p,str(OUT/(name+'.step')))
    cq.exporters.export(print_orientation(name,p),str(OUT/(name+'.stl')),tolerance=.025,angularTolerance=.08)
    re=cq.importers.importStep(str(OUT/(name+'.step')))
    m=trimesh.load_mesh(OUT/(name+'.stl'))
    assert re.val().isValid() and len(re.solids().vals())==1
    assert m.is_watertight and m.is_winding_consistent and m.body_count==1,name
    b=p.val().BoundingBox()
    report['parts'][name]={'valid_step':True,'closed_single_body_stl':True,'volume_mm3':round(p.val().Volume(),3),
      'assembled_bounds_mm':[round(b.xlen,3),round(b.ylen,3),round(b.zlen,3)]}

# Reference hardware has no printable STL deliverables.
motor=box(0,-P['motor_body_length_reference']/2,H-P['motor_width_reference']/2,P['motor_width_reference'],P['motor_body_length_reference'],P['motor_width_reference'])
motor=motor.union(cy(0,0,H,P['motor_boss_diameter_assumed']/2,2))
shaft=cy(0,0,H,P['motor_shaft_diameter_assumed']/2,P['motor_shaft_length_assumed'])
motor=motor.union(shaft)
bolt=cz(0,py,bolt_top,2.5,P['tip_bolt_length']).union(hexz(0,py,bolt_top-3.5,8,3.5))
nut=hexz(0,py,nut_floor+.1,8,4.3).rotate((0,py,0),(0,py,1),30).cut(cz(0,py,nut_floor,2.55,5))
locknut=hexz(0,py,P['plunger_bottom_z']-4.3,8,4.3).cut(cz(0,py,P['plunger_bottom_z']-4.5,2.55,5))
clamp_screw=cz(6.5,clamp_y,H-8,1.5,16).union(cz(6.5,clamp_y,H-11,2.75,3))
clamp_nut=hexz(6.5,clamp_y,H+5.3,5.5,2.4).cut(cz(6.5,clamp_y,H+5,1.6,4))
# Boss OD is NOT the fastener thread size. Mounting bolts deliberately omitted.
mount_bolts=[]
motor_bolts=[]
for x in [-15.5,15.5]:
    for z in [H-15.5,H+15.5]:
        motor_bolts.append(cy(x,-3,z,1.5,10).union(cy(x,7,z,2.75,3)))

print('Checking rigid motion through a complete revolution...',flush=True)
for theta in range(0,361,10):
    dz=stroke(theta); moving=finger.translate((0,0,-dz)); disk=rotate_cam(cam,theta)
    collisions={'body_finger':ivol(body,moving),'body_cam':ivol(body,disk),
      'cam_finger':ivol(disk,moving),'motor_cam':ivol(motor,disk),
      'body_tip_bolt':ivol(body,bolt.translate((0,0,-dz)))}
    for k,v in collisions.items(): assert v < 1e-5,(theta,k,v)
    gap=min_dist(disk,moving)
    assert gap < 1e-5,(theta,'follower lost cam contact',gap)
    report['motion'].append({'angle_deg':theta,'stroke_mm':round(dz,5),'intersection_mm3':collisions,'cam_follower_gap_mm':gap})
assert ivol(body,motor)<1e-5
assert ivol(finger,bolt)<1e-5
assert ivol(finger,nut)<1e-5
assert 8.0 < 8.3 < 8.0/math.cos(math.pi/6)  # nut across flats < pocket < across corners
assert ivol(finger,locknut)<1e-5
assert ivol(cam,clamp_screw)<1e-5
assert ivol(cam,clamp_nut)<1e-5
assert ivol(cap,bolt)<1e-5
for b in motor_bolts:
    assert ivol(body,b)<1e-5
for b in mount_bolts: assert ivol(motor,b)<1e-5
# Check measured boss cylinders over full base thickness and installation approach.
boss_checks=[]
for lift in [0,1,3,6,10]:
    for x in [-pitch/2,pitch/2]:
        boss=cz(x,P['mount_hole_row_y'],0,P['mount_hole_diameter_measured']/2,6)
        collision=ivol(body.translate((0,0,lift)),boss)
        assert collision<1e-5
        boss_checks.append({'x':x,'body_lift_mm':lift,'collision_mm3':collision})
report['boss_insertion_checks']=boss_checks
# Wheel bodies below plate, and large bolt/washer envelopes above plate.
# Proxy dimensions/positions are estimates, not claimed measurements of the carriage.
wheel_checks=[]
for side in [-1,1]:
    for dx in [-2.5,0,2.5]:
        for dy in [-2,0,2]:
            x=side*P['wheel_relief_center_x']+dx
            y=P['wheel_relief_center_y']+dy
            head=cz(x,y,0,P['wheel_head_proxy_radius'],P['wheel_head_proxy_height'])
            wheel=cz(x,y,-18,13,15)
            for obj in [head,wheel]:
                assert ivol(body,obj)<1e-5,(side,dx,dy,'estimated wheel envelope collision')
            wheel_checks.append({'head_center_xy':[x,y],'head_diameter_mm':2*P['wheel_head_proxy_radius'],
              'head_height_mm':P['wheel_head_proxy_height'],'clear':True,'min_distance_mm':min_dist(body,head)})
report['estimated_wheel_envelope_checks']=wheel_checks
assert collar_bottom-upper_top-2*e > P['spring_max_solid_height']
adjustment_checks=[]
for keyboard_height in [15,25,40]:
    tip_shift=keyboard_height-P['keyboard_height_assumed']
    for theta in [0,90,180]:
        down=stroke(theta)
        moved_bolt=bolt.translate((0,0,tip_shift-down))
        moved_cap=cap.translate((0,0,tip_shift-down))
        moved_finger=finger.translate((0,0,-down))
        assert ivol(moved_finger,moved_bolt)<1e-5
        assert ivol(body,moved_bolt)<1e-5
        assert ivol(body,moved_cap)<1e-5
        assert ivol(moved_cap,moved_bolt)<1e-5
        assert bolt_top+tip_shift+P['tip_bolt_length'] > nut_floor+nut_h
        assert bolt_top+tip_shift < P['plunger_bottom_z']-4.3
        adjustment_checks.append({'keyboard_height_mm':keyboard_height,'cam_angle_deg':theta,'clear':True})
report['adjustment_checks']=adjustment_checks
report['checks']={'all_rigid_motion_samples_clear':True,'cam_contact_all_samples':True,
 'manual_assembly_path':'Insert finger and spring from above before mounting eccentric; insert nut from front and tip bolt from below.',
 'spring_min_compression_clearance_mm':collar_bottom-upper_top-2*e-P['spring_max_solid_height']}

# Readable compressed-coil reference. Not a spring engineering specification.
def spring_shape(length):
    w=P['spring_reference_wire']; md=P['spring_reference_mean_diameter']; n=P['spring_reference_turns']
    rise=length-w
    helix=cq.Wire.makeHelix(rise/n,rise,md/2)
    sp=cq.Workplane('XZ').center(md/2,0).circle(w/2).sweep(helix,isFrenet=True)
    return sp.translate((0,py,upper_top+w/2))
spring=spring_shape(collar_bottom-upper_top)
assert ivol(spring,body)<1e-5
assert ivol(spring,finger)<1e-5
report['checks']['reference_spring_home_clear']=True
colors={'body':(.12,.44,.73),'finger':(.78,.83,.88),'cam':(.96,.48,.1),
 'motor':(.22,.25,.29),'hardware':(.58,.61,.64),'cap':(.12,.14,.17),'spring':(.62,.65,.68)}
references=[('motor_REFERENCE',motor,colors['motor']),('spring_REFERENCE',spring,colors['spring']),
 ('M5x50_tip_bolt_REFERENCE',bolt,colors['hardware']),('M5_captive_nut_REFERENCE',nut,colors['hardware']),
 ('M5_locknut_REFERENCE',locknut,colors['hardware']),('M3x16_clamp_screw_REFERENCE',clamp_screw,colors['hardware']),
 ('M3_clamp_nut_REFERENCE',clamp_nut,colors['hardware'])]
references += [(f'M3_motor_screw_{i}_REFERENCE',b,colors['hardware']) for i,b in enumerate(motor_bolts)]
references += [(f'M5_mount_screw_{i}_REFERENCE',b,colors['hardware']) for i,b in enumerate(mount_bolts)]
render_items=[]
assembly=cq.Assembly(name='Finger_cam_V2_HOME')
for name,p,col in [('body',body,colors['body']),('finger',finger,colors['finger']),('cam',cam,colors['cam']),('soft_tip',cap,colors['cap'])]+references:
    assembly.add(p,name=name,color=cq.Color(*col))
    path=WORK/(name+'.stl');cq.exporters.export(p,str(path),tolerance=.07,angularTolerance=.12)
    render_items.append({'name':name,'path':str(path),'color':col})
assembly.save(str(OUT/'00_assembly_HOME.step'))
pressed=cq.Assembly(name='Finger_cam_V2_PRESSED')
for name,p,col in [('body',body,colors['body']),('motor_REFERENCE',motor,colors['motor']),
 ('finger',finger.translate((0,0,-2*e)),colors['finger']),('cam',rotate_cam(cam,180),colors['cam']),
 ('tip_bolt_REFERENCE',bolt.translate((0,0,-2*e)),colors['hardware']),
 ('soft_tip',cap.translate((0,0,-2*e)),colors['cap'])]: pressed.add(p,name=name,color=cq.Color(*col))
pressed.save(str(OUT/'00_assembly_PRESSED.step'))
cq.exporters.export(cq.Compound.makeCompound([body.val(),finger.val(),cam.val(),cap.val()]),str(OUT/'00_printed_parts_assembly.step'))
# Validate re-import of every assembly as well.
for filename in ['00_assembly_HOME.step','00_assembly_PRESSED.step','00_printed_parts_assembly.step']:
    imported=cq.importers.importStep(str(OUT/filename))
    assert all(s.isValid() for s in imported.solids().vals())
report['checks']['assemblies_step_reimport_valid']=True
(WORK/'render_parts.json').write_text(json.dumps(render_items,indent=2),encoding='utf-8')
(OUT/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'output':str(OUT),'parts':report['parts'],'derived':report['derived'],'checks':report['checks']},ensure_ascii=False,indent=2),flush=True)
