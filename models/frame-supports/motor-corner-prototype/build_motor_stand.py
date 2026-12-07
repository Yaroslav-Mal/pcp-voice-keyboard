"""One-piece plastic stand with lowered vertical stepper pocket, units mm.
Requires CadQuery 2.7. Edit parameters.json; run python build_motor_stand.py.
STL and STEP contain ONLY the printable stand, not the reference motor.
"""
from pathlib import Path
import json
import cadquery as cq
import numpy as np

ROOT = Path(__file__).resolve().parent
P = json.loads((ROOT / 'parameters.json').read_text())

def box(x,y,z,dx,dy,dz):
    return cq.Workplane('XY').box(dx,dy,dz,centered=(False,False,False)).translate((x,y,z))

def dimensions():
    p=P
    t=p['tray_size_mm']; w=p['pocket_wall_thickness_mm']
    iw=p['motor_width_mm']+p['motor_total_fit_clearance_mm']
    idepth=p['motor_depth_mm']+p['motor_total_fit_clearance_mm']
    x=t/2-w; y=-t/2
    top=p['tray_height_mm']; floor=top-p['motor_height_mm']
    return dict(tray=t,wall=w,inner_width=iw,inner_depth=idepth,
                x=x,y=y,cx=x+w+iw/2,cy=y+w+idepth/2,
                outer_width=iw+2*w,outer_depth=idepth+2*w,
                seat_z=floor,bottom_z=floor-p['motor_floor_thickness_mm'],top_z=top)

def make_stand():
    p=P; d=dimensions(); t=d['tray']; c=p['column_size_mm']
    bt=p['base_thickness_mm']; top=d['top_z']; tf=p['tray_floor_thickness_mm']
    flare=(t-c)/2
    foot=(cq.Workplane('XY').rect(p['base_width_mm'],p['base_depth_mm']).extrude(bt)
          .edges('|Z').fillet(p['base_corner_radius_mm']).translate((p['base_center_x_mm'],0,0)))
    column=box(-c/2,-c/2,bt,c,c,top-tf-bt)
    transition=(cq.Workplane('XY').workplane(offset=top-tf-flare).rect(c,c)
                .workplane(offset=flare).rect(t,t).loft())
    tray=box(-t/2,-t/2,top-tf,t,t,tf)
    lip=p['tray_lip_thickness_mm']; lh=p['tray_lip_height_mm']
    # Three-sided tray as approved in the concept. Motor pocket is on the right.
    for wall in [box(-t/2,-t/2,top,lip,t,lh),
                 box(-t/2,-t/2,top,t,lip,lh),
                 box(-t/2,t/2-lip,top,t,lip,lh)]:
        tray=tray.union(wall)
    pocket=box(d['x'],d['y'],d['bottom_z'],d['outer_width'],d['outer_depth'],top-d['bottom_z'])
    cavity=box(d['x']+d['wall'],d['y']+d['wall'],d['seat_z'],
               d['inner_width'],d['inner_depth'],p['motor_height_mm']+1)
    pocket=pocket.cut(cavity)
    # Open-top, open-front slot also cuts the floor edge; nothing blocks a low plug.
    sw=p['connector_slot_width_mm']
    slot=box(d['cx']-sw/2,d['y']-1,d['bottom_z']-1,
             sw,d['wall']+p['connector_floor_notch_depth_mm']+1,top-d['bottom_z']+2)
    pocket=pocket.cut(slot)
    result=foot.union(column).union(transition).union(tray).union(pocket)
    # Four column ribs. Positive overlap with both foot and column.
    rib=(cq.Workplane('XZ').polyline([(c/2-1,bt-1),(39,bt-1),(c/2-1,60)])
         .close().extrude(p['column_gusset_thickness_mm']/2,both=True))
    for angle in [0,90,180,270]:
        result=result.union(rib.rotate((0,0,0),(0,0,1),angle))
    # Two long webs support the motor shelf; slope is approximately 45 degrees.
    tip=d['x']+d['outer_width']
    web=(cq.Workplane('XZ').polyline([(c/2-1,bt-1),(tip-(d['bottom_z']-(bt-1)),bt-1),
                                     (tip,d['bottom_z']),(tip,d['bottom_z']+2),
                                     (c/2-1,d['bottom_z']+2)])
         .close().extrude(p['pocket_gusset_thickness_mm']/2,both=True))
    for y in [-21,5]:
        result=result.union(web.translate((0,y,0)))
    result=result.clean()
    assert len(result.solids().vals())==1
    assert result.val().isValid()
    return result

def reference_motor():
    """Simplified envelope for checks and preview ONLY; not an identified motor model."""
    d=dimensions();p=P
    mw=p['motor_width_mm']; md=p['motor_depth_mm']; h=p['motor_height_mm']
    motor=box(d['cx']-mw/2,d['cy']-md/2,d['seat_z'],mw,md,h)
    # Width and vertical position of connector have not been measured.
    # Test a centered 22mm-wide envelope extending 2mm below the motor bottom.
    connector=box(d['cx']-11,d['cy']-md/2-p['connector_projection_mm'],d['seat_z']-2,
                  22,p['connector_projection_mm']+0.2,12)
    # Illustrative cable keep-out: passes outside the front, then vertically down.
    cable=box(d['cx']-6,d['y']-25,0,12,12,d['seat_z']+8)
    cable=cable.union(box(d['cx']-6,d['y']-25,d['seat_z']-2,12,25,10))
    return motor,connector,cable

def stl_check(path):
    with path.open('rb') as f:
        f.read(80);num=int.from_bytes(f.read(4),'little')
        a=np.fromfile(f,dtype=np.dtype([('normal','<f4',(3,)),('v','<f4',(3,3)),('attr','<u2')]),count=num)
    v=a['v'].astype(float)
    _,idx=np.unique(np.round(v.reshape(-1,3),5),axis=0,return_inverse=True)
    faces=idx.reshape(-1,3)
    edges=np.concatenate([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]])
    normalized=np.sort(edges,axis=1)
    unique,inverse,counts=np.unique(normalized,axis=0,return_inverse=True,return_counts=True)
    assert np.all(counts==2), 'Nonmanifold edge'
    orientation=np.where(edges[:,0]<edges[:,1],1,-1)
    assert np.all(np.bincount(inverse,weights=orientation)==0),'Inconsistent face winding'
    volume=float(np.sum(np.einsum('ij,ij->i',v[:,0],np.cross(v[:,1],v[:,2])))/6)
    assert volume>0
    adjacency={}
    for a,b in unique:
        adjacency.setdefault(int(a),[]).append(int(b));adjacency.setdefault(int(b),[]).append(int(a))
    todo=[next(iter(adjacency))];seen=set(todo)
    while todo:
        for q in adjacency[todo.pop()]:
            if q not in seen:seen.add(q);todo.append(q)
    assert len(seen)==len(adjacency),'Disconnected mesh'
    return dict(triangle_count=num,closed_manifold=True,consistent_winding=True,
                connected_mesh=True,volume_cm3=volume/1000)

def export_and_verify():
    stand=make_stand()
    for ext in ['step','stl']:
        path=ROOT/('motor_stand_v2.'+ext)
        if ext=='stl':cq.exporters.export(stand,str(path),tolerance=.04,angularTolerance=.12)
        else:cq.exporters.export(stand,str(path))
    imported=cq.importers.importStep(str(ROOT/'motor_stand_v2.step'))
    assert imported.val().isValid() and len(imported.solids().vals())==1
    assert abs(imported.val().Volume()-stand.val().Volume())<.01
    envelopes=reference_motor()
    collision={}
    for name,env in zip(['motor_body','assumed_connector','illustrative_cable_route'],envelopes):
        collision[name]=float(stand.intersect(env).val().Volume())
        assert collision[name]<1e-6,(name,collision[name])
    # Whole downward insertion path; connector slot stays open throughout.
    for z in [0,5,15,35,60]:
        for env in envelopes[:2]:
            assert stand.intersect(env.translate((0,0,z))).val().Volume()<1e-6
    b=stand.val().BoundingBox()
    report=dict(cad_valid=True,solid_count=1,step_roundtrip=True,
                size_mm=[b.xlen,b.ylen,b.zlen],cad_volume_cm3=stand.val().Volume()/1000,
                motor_pocket=dimensions(),collisions_mm3=collision,
                vertical_insertion_path_clear=True,stl=stl_check(ROOT/'motor_stand_v2.stl'),
                limitations=['Motor depth assumed equal to measured width (square body).',
                             'Connector width and vertical position assumed for envelope check.',
                             'No real-world fit, thermal, stability or load test performed.',
                             'Frame tray follows approved concept; belt alignment must be checked on assembly.'])
    (ROOT/'geometry_checks.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=='__main__':export_and_verify()
