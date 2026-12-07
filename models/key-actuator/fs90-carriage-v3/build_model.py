"""V3: top carriage, beam below, outboard plunger pointing DOWN (-Z).
Units mm. Prototype: actual carriage holes, beam envelope and stock horn unverified.
Requires cadquery, numpy, matplotlib, pillow. Run to regenerate deliverables.
"""
from pathlib import Path
import json, math
import cadquery as cq
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon, FancyArrowPatch

OUT=Path(__file__).parent
MOUNT_PITCH=14.0  # PHOTO ESTIMATE, NOT MEASURED. Slots cover 8..20 mm.
MOUNT_SLOT_LENGTH=10.4
MOUNT_SLOT_WIDTH=4.4
BODY_L,BODY_W,EAR_PITCH=23.2,12.5,27.0
SERVO_Y,SERVO_Z=-66.0,-28.0
PX,PY=-29.0,-73.3
ROD_D,BORE_D=6.0,6.5
STROKE=4.0
# Reserved space for a hypothetical beam, NOT a measured Ender-3 beam.
# Origin: centre of the two free mounting holes; top metal face Z=0.
BEAM_Y_MIN,BEAM_Y_MAX=-30.0,10.0
BEAM_Z_MIN,BEAM_Z_MAX=-45.0,-5.0

def box(x0,x1,y0,y1,z0,z1):
    return cq.Workplane('XY').box(x1-x0,y1-y0,z1-z0).translate(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2))
def cz(x,y,z,h,d):return cq.Workplane('XY',origin=(x,y,z)).circle(d/2).extrude(h)
def cx(x,y,z,h,d):return cq.Workplane('YZ',origin=(x,y,z)).circle(d/2).extrude(h)
def cy(x,y,z,h,d):
    return cq.Workplane(cq.Plane(origin=(x,y,z),xDir=(1,0,0),normal=(0,1,0))).circle(d/2).extrude(h)
def slots(s,z,h):
    for x in [-MOUNT_PITCH/2,MOUNT_PITCH/2]:
        s=s.cut(cq.Workplane('XY',origin=(x,0,z)).slot2D(MOUNT_SLOT_LENGTH,MOUNT_SLOT_WIDTH).extrude(h))
    return s

holder_fix=[(-8,-18),(8,-38)] # (X,Z), bolt axes Y
guide_fix=[(-10,-54),(10,-54)]
parts={}

# Bridge over beam, then drop OUTSIDE its near edge. L profile.
bracket=box(-17,17,-44,6,6,11).union(box(-17,17,-44,-38,-62,6))
for x in [-17,13]:
    gusset=cq.Workplane('YZ',origin=(x,0,0)).polyline([(-38,6),(-30,6),(-38,-2)]).close().extrude(4)
    bracket=bracket.union(gusset)
bracket=slots(bracket,5,7)
for x,z in holder_fix+guide_fix:bracket=bracket.cut(cy(x,-45,z,8,3.4))
parts['01_over_beam_bracket']=bracket

spacer=box(-14,14,-6,6,0,6).edges('|Z').fillet(1.5)
parts['02_top_spacer']=slots(spacer,-1,8)

# Separate servo holder, flat mounting foot on the outer face of the drop wall.
holder=box(-17,17,-48,-44,-42,-14).union(box(-17,-13,-85,-44,-42,-14))
holder=holder.cut(box(-18,-12,SERVO_Y-(BODY_L+.6)/2,SERVO_Y+(BODY_L+.6)/2,SERVO_Z-(BODY_W+.6)/2,SERVO_Z+(BODY_W+.6)/2))
for y in [SERVO_Y-EAR_PITCH/2,SERVO_Y+EAR_PITCH/2]:holder=holder.cut(cx(-18,y,SERVO_Z,6,2.4))
for x,z in holder_fix:holder=holder.cut(cy(x,-49,z,6,3.4))
parts['03_FS90_side_holder']=holder

# Guide is supported from behind AND from one side, out of horn sweep.
guide=box(-42,17,-48,-44,-62,-45)
guide=guide.union(box(-42,-35,-80,-44,-60,-54))
guide=guide.union(box(-42,-19,-81,-65,-60,-48))
guide=guide.cut(cz(PX,PY,-61,14,BORE_D))
guide=guide.cut(cz(PX,PY,-48.8,.9,9.5))
for x,z in guide_fix:guide=guide.cut(cy(x,-49,z,6,3.4))
parts['04_plunger_guide']=guide

rod=cz(PX,PY,-37,3,10).union(cz(PX,PY,-78,41,ROD_D))
rod=rod.cut(cx(PX-4,PY,-61.2,8,2.2))
parts['05_downward_plunger']=rod

parts['00A_mount_test']=slots(box(-14,14,-6,6,0,1.6).edges('|Z').fillet(1),-1,4)
test=box(-20,20,-11.5,11.5,0,1.6).cut(box(-11.9,11.9,-6.55,6.55,-1,3))
for x in [-13.5,13.5]:test=test.cut(cz(x,0,-1,4,2.4))
parts['00B_servo_test']=test
slide=box(-10,10,-7,7,0,5)
for x,d in [(-4.5,6.4),(4.5,6.7)]:slide=slide.cut(cz(x,0,-1,7,d))
parts['00C_slide_test']=slide

def print_orientation(name,s):
    if name in ['01_over_beam_bracket','03_FS90_side_holder','04_plunger_guide']:
        s=s.rotate((0,0,0),(0,1,0),-90)
    if name=='05_downward_plunger':s=s.rotate((0,0,0),(1,0,0),180)
    b=s.val().BoundingBox()
    return s.translate((-(b.xmin+b.xmax)/2,-(b.ymin+b.ymax)/2,-b.zmin))

checks={'coordinate_system':'+X along beam, +Y toward photo top, +Z upward; press is -Z','parts':{},'physical_fit_verified':False}
for name,s in parts.items():
    assert len(s.solids().vals())==1 and s.val().isValid(),name
    cq.exporters.export(s,str(OUT/(name+'.step')))
    cq.exporters.export(print_orientation(name,s),str(OUT/(name+'.stl')),tolerance=.025,angularTolerance=.1)
    back=cq.importers.importStep(str(OUT/(name+'.step')))
    assert back.val().isValid() and abs(back.val().Volume()-s.val().Volume())<.01
    b=s.val().BoundingBox()
    checks['parts'][name]={'valid_single_solid':True,'step_roundtrip':True,'volume_mm3':round(s.val().Volume(),2),'bbox_mm':[round(b.xlen,2),round(b.ylen,2),round(b.zlen,2)]}

main=list(parts)[:5]
for i,a in enumerate(main):
    for b in main[i+1:]:assert parts[a].intersect(parts[b]).val().Volume()<1e-5,(a,b)
for step in np.linspace(0,STROKE,9):
    moved=rod.translate((0,0,-float(step)))
    for name in main[:4]:assert moved.intersect(parts[name]).val().Volume()<1e-5,(step,name)

# FS90 reference shell: under-ear datum x=-17, shaft points toward -X.
servo=box(-17,-.6,SERVO_Y-11.6,SERVO_Y+11.6,SERVO_Z-6.25,SERVO_Z+6.25)
servo=servo.union(box(-19.4,-17,SERVO_Y-16.3,SERVO_Y+16.3,SERVO_Z-5.9,SERVO_Z+5.9))
for y in [SERVO_Y-13.5,SERVO_Y+13.5]:servo=servo.cut(cx(-20,y,SERVO_Z,4,2))
servo=servo.union(box(-23.6,-19.4,SERVO_Y-11.6,SERVO_Y+11.6,SERVO_Z-6.25,SERVO_Z+6.25))
AXIS_Y=SERVO_Y+5.35
servo=servo.union(cx(-27.9,AXIS_Y,SERVO_Z,4.3,4.8))
for name in main:assert servo.intersect(parts[name]).val().Volume()<1e-5,('FS90',name)

beam=box(-95,95,BEAM_Y_MIN,BEAM_Y_MAX,BEAM_Z_MIN,BEAM_Z_MAX)
for name,s in list(parts.items())[:5]+[('servo',servo)]:
    assert beam.intersect(s).val().Volume()<1e-5,('beam',name)

# Schematic stock horn, actual user horn remains to be measured.
def horn_at(angle):
    s=cq.Workplane('YZ',origin=(-30,AXIS_Y,SERVO_Z)).center(-6.5,0).slot2D(17,4).extrude(2)
    return s.rotate((-29,AXIS_Y,SERVO_Z),(-28,AXIS_Y,SERVO_Z),angle)
horn=horn_at(16)
# Check sweep against fixed printed bodies only. Contact with plunger is intentional.
for a in [0,8,16,24,32,40]:
    for name in main[:4]:assert horn_at(a).intersect(parts[name]).val().Volume()<1e-5,('horn',a,name)

plate=box(-25.8,25.8,-24.5,16,-3,0)
for x in [-7,7]:plate=plate.cut(cz(x,0,-4,5,3))
colors=['#e99536','#9aa7ae','#d78328','#e99536','#c94e3e']
asm=cq.Assembly(name='V3_PRINTED_PARTS')
for name,col in zip(main,colors):asm.add(parts[name],name=name,color=cq.Color(col))
asm.save(str(OUT/'assembly_PRINTED_PARTS.step'))
refs=cq.Assembly(name='V3_REFERENCE_SCENE_NOT_FOR_PRINT')
for name,col in zip(main,colors):refs.add(parts[name],name=name,color=cq.Color(col))
for name,s,col in [('REF_FS90_envelope',servo,'#3476a2'),('REF_stock_horn_UNMEASURED',horn,'#d5dadc'),('REF_top_plate_APPROXIMATE',plate,'#424952'),('REF_beam_RESERVED_SPACE_NOT_MEASURED',beam,'#737b83')]:
    refs.add(s,name=name,color=cq.Color(col))
refs.save(str(OUT/'assembly_WITH_REFERENCES.step'))
checks.update({'printed_parts_no_collisions':True,'checked_downward_stroke_mm':STROKE,'FS90_reference_clear':True,'reserved_beam_envelope_clear':True,'reserved_beam_y_mm':[BEAM_Y_MIN,BEAM_Y_MAX],'reserved_beam_z_mm':[BEAM_Z_MIN,BEAM_Z_MAX],'beam_is_measured':False,'stock_horn_actual_fit_verified':False,'horn_approx_sweep_checked_deg':[0,40],'mount_pitch_photo_estimate_mm':MOUNT_PITCH,'tip_rest_z_mm':-78,'tip_pressed_z_mm':-82})
(OUT/'validation.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')

# Exact orthographic outlines, projected along X. X is hidden in this view.
# Horizontal plotted coordinate is -Y, so the outboard mechanism appears right.
fig,ax=plt.subplots(figsize=(12,8))
ax.set_aspect('equal');ax.set_xlim(-23,99);ax.set_ylim(-94,24)
def rect(y0,y1,z0,z1,color,edge='#35404a',alpha=1):
    p=Rectangle((-y1,z0),y1-y0,z1-z0,facecolor=color,edgecolor=edge,lw=1.2,alpha=alpha);ax.add_patch(p)
rect(BEAM_Y_MIN,BEAM_Y_MAX,BEAM_Z_MIN,BEAM_Z_MAX,'#dce0e4')
ax.text(10,-24,'Место под балку*',ha='center',fontsize=11,color='#26313b')
rect(-24.5,16,-3,0,'#4c555e');rect(-6,6,0,6,'#aab3ba')
rect(-44,6,6,11,colors[0]);rect(-44,-38,-62,6,colors[0])
rect(-48,-44,-42,-14,colors[2]);rect(-85,-44,-42,-14,'#f4dab8')
rect(-77.6,-54.4,-34.25,-21.75,'#3476a2')
rect(-48,-44,-62,-45,colors[3]);rect(-80,-44,-60,-54,colors[3])
rect(-81,-65,-60,-48,colors[3])
rect(PY-3,PY+3,-78,-37,colors[4]);rect(PY-5,PY+5,-37,-34,colors[4])
sy=np.linspace(-37,-48,13);sx=np.array([(-1)**i*3.8-PY for i in range(len(sy))])
ax.plot(sx,sy,color='#49535c',lw=1.8)
theta=math.radians(16)
ax.plot([-AXIS_Y,-AXIS_Y+14.8*math.cos(theta)],[SERVO_Z,SERVO_Z-14.8*math.sin(theta)],color='#d9dde1',lw=9,solid_capstyle='round')
ax.add_patch(Circle((-AXIS_Y,SERVO_Z),2,fc='#303a43'))
ax.add_patch(Rectangle((-19,-90),113,4,fc='#65717a',ec='#35404a'))
for x in range(-16,91,12):ax.add_patch(Rectangle((x,-86),10,6,fc='#cbd2d8',ec='#56616b'))
ax.annotate('Каретка сверху',xy=(-8,0),xytext=(-21,18),fontsize=12,arrowprops={'arrowstyle':'->','color':'#35404a'})
ax.annotate('Крепление\nогибает балку',xy=(41,-4),xytext=(47,16),fontsize=12,arrowprops={'arrowstyle':'->','color':'#35404a'})
ax.annotate('FS90',xy=(63,-22),xytext=(81,-7),fontsize=12,arrowprops={'arrowstyle':'->','color':'#35404a'})
ax.annotate('Шток',xy=(-PY,-69),xytext=(84,-69),fontsize=12,arrowprops={'arrowstyle':'->','color':'#35404a'})
ax.add_patch(FancyArrowPatch((84,-73),(84,-81),arrowstyle='-|>',mutation_scale=14,color=colors[4],lw=2))
ax.text(19,-79,'Клавиатура снизу',fontsize=12)
ax.annotate('',xy=(30,-10),xytext=(38,-10),arrowprops={'arrowstyle':'<->','color':'#35404a'})
ax.text(34,-8,'8',ha='center',fontsize=10)
ax.set_axis_off()
fig.suptitle('V3 · реальная компоновка CAD, вид вдоль балки',fontsize=18,y=.96)
fig.text(.12,.04,'* Область балки 40 × 40 мм задана условно. Реальная балка, крепёж и ролики требуют примерки.',fontsize=10)
fig.savefig(OUT/'side_view.png',dpi=180,bbox_inches='tight');plt.close(fig)
print(json.dumps({'version':3,'parts':len(parts),'checks_passed':True,'tip_downward':True},ensure_ascii=False))
