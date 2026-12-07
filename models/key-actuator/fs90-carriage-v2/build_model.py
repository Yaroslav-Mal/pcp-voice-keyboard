"""FS90 keyboard actuator, v2 prototype. Millimetres. Requires cadquery, numpy, matplotlib.
Global XY: carriage face; +Y toward photo top; +Z toward keyboard.
Origin: midpoint between the TWO free front mounting holes (photo estimate).
Run this file to regenerate STEP/STL and previews. No native SolidWorks feature tree.
"""
from pathlib import Path
import json, math
import cadquery as cq
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

OUT=Path(__file__).parent
SPACING=14.0   # PHOTO ESTIMATE, adjustable 8..20 mm with Ø4.4 slots
SLOT_LENGTH=10.4
SLOT_WIDTH=4.4
SERVO_L=23.2   # FEETECH FS90 drawing
SERVO_W=12.5
EAR_SPACING=27.0
PX,PY=-29.0,-19.3
SHAFT_D=6.0
BORE_D=6.5
parts={}

def box(x0,x1,y0,y1,z0,z1):
    return cq.Workplane('XY').box(x1-x0,y1-y0,z1-z0).translate(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2))

def cz(x,y,z,h,d):
    return cq.Workplane('XY',origin=(x,y,z)).circle(d/2).extrude(h)

def cx(x,y,z,h,d):
    return cq.Workplane('YZ',origin=(x,y,z)).circle(d/2).extrude(h)

def slots(s,z,h):
    for x in (-SPACING/2,SPACING/2):
        s=s.cut(cq.Workplane('XY',origin=(x,0,z)).slot2D(SLOT_LENGTH,SLOT_WIDTH).extrude(h))
    return s

def holes(s,points,z,h,d=3.4):
    for x,y in points:s=s.cut(cz(x,y,z,h,d))
    return s

servo_fix=[(-5,-10),(-5,-21)]
guide_fix=[(-33.5,-16),(-33.5,-22)]

# Rigid universal adapter. Spacer below it clears the central plate surface.
adapter=box(-43,13,-25,6,6,11).edges('|Z').fillet(2)
adapter=slots(adapter,5,7)
adapter=holes(adapter,servo_fix+guide_fix,5,7)
parts['01_adapter']=adapter

spacer=box(-14,14,-6,6,0,6).edges('|Z').fillet(1.5)
parts['02_spacer']=slots(spacer,-1,8)

# FS90 is inserted from -X toward +X; ears land on x=-17 face.
# Body behind the ears fits through a 23.8 x 13.1 clearance window.
foot=box(-17,3,-25,-5,11,15)
wall=box(-17,-13,-32,8,11,39)
holder=foot.union(wall)
holder=holder.cut(box(-18,-12,-12-(SERVO_L+.6)/2,-12+(SERVO_L+.6)/2,28-(SERVO_W+.6)/2,28+(SERVO_W+.6)/2))
for y in [-12-EAR_SPACING/2,-12+EAR_SPACING/2]:
    holder=holder.cut(cx(-18,y,28,6,2.4))
holder=holes(holder,servo_fix,10,6)
parts['03_FS90_holder']=holder

# Separate guide, no printed hinge or printed spline. Spring returns the plunger.
guide=box(-43,-30,-25,-12,11,16)
guide=guide.union(box(-43,-37,-25,-13,15,55))
guide=guide.union(box(-43,-18,-25,-13,43,55))
guide=guide.cut(cz(PX,PY,42,14,BORE_D))
# Shallow spring locating pocket, not a load-bearing press fit.
guide=guide.cut(cz(PX,PY,43,0.8,9.5))
guide=holes(guide,guide_fix,10,7)
parts['04_plunger_guide']=guide

plunger=cz(PX,PY,31,3,10).union(cz(PX,PY,34,36,SHAFT_D))
# A removable M2 transverse bolt is the RETURN stop against the guide front face.
# Never print this bolt as part of the shaft.
plunger=plunger.cut(cx(PX-4,PY,56.2,8,2.2))
parts['05_plunger']=plunger

# Test coupons, exported separately; do these before committing full print.
coupon=box(-14,14,-6,6,0,1.6).edges('|Z').fillet(1)
parts['00A_mount_test']=slots(coupon,-1,4)
gauge=box(-20,20,-11.5,11.5,0,1.6)
gauge=gauge.cut(box(-(SERVO_L+.6)/2,(SERVO_L+.6)/2,-(SERVO_W+.6)/2,(SERVO_W+.6)/2,-1,3))
gauge=holes(gauge,[(-13.5,0),(13.5,0)],-1,4,d=2.4)
parts['00B_servo_test']=gauge
gauge2=box(-10,10,-7,7,0,5)
for x,d in [(-4.5,6.4),(4.5,6.7)]:gauge2=gauge2.cut(cz(x,0,-1,7,d))
parts['00C_slide_test']=gauge2

# Local STL orientation chosen to keep supports away from bearing bore and shaft.
def print_position(name,s):
    if name=='03_FS90_holder':s=s.rotate((0,0,0),(0,1,0),-90)
    if name=='04_plunger_guide':s=s.rotate((0,0,0),(1,0,0),180)
    bb=s.val().BoundingBox()
    return s.translate((-(bb.xmin+bb.xmax)/2,-(bb.ymin+bb.ymax)/2,-bb.zmin))

validation={}
for name,s in parts.items():
    assert len(s.solids().vals())==1 and s.val().isValid(),name
    cq.exporters.export(s,str(OUT/(name+'.step')))
    cq.exporters.export(print_position(name,s),str(OUT/(name+'.stl')),tolerance=.025,angularTolerance=.1)
    back=cq.importers.importStep(str(OUT/(name+'.step')))
    assert back.val().isValid() and abs(back.val().Volume()-s.val().Volume())<.01,name
    bb=s.val().BoundingBox()
    validation[name]={'valid_single_solid':True,'step_roundtrip':True,'volume_mm3':round(s.val().Volume(),2),'bbox_mm':[round(bb.xlen,2),round(bb.ylen,2),round(bb.zlen,2)]}

colors=['#2f8b9a','#8ca3ae','#f1a54b','#557bb5','#e37651']
main=list(parts)[:5]
asm=cq.Assembly(name='FS90_v2_PROTOTYPE')
for name,col in zip(main,colors):asm.add(parts[name],name=name,color=cq.Color(col))
asm.save(str(OUT/'assembly_PRINTED_PARTS.step'))

# Check printed parts at rest and through a 4 mm stroke, as well as servo envelope.
checks=[]
for i,a in enumerate(main):
    for b in main[i+1:]:
        v=parts[a].intersect(parts[b]).val().Volume()
        checks.append({'a':a,'b':b,'intersection_mm3':round(v,6)})
        assert v<1e-5,(a,b,v)
for stroke in [0,1,2,3,4]:
    moved=plunger.translate((0,0,stroke))
    for name in main[:4]:assert moved.intersect(parts[name]).val().Volume()<1e-5,(stroke,name)

# Reference-only servo shell derived from FS90 dimensional drawing (not printable).
# Ear underside 16.4 mm from case bottom, thickness 2.4, total incl shaft 27.3.
servo=box(-13,3.4,-23.6,-.4,21.75,34.25)
servo=servo.union(box(-15.4,-13,-28.3,4.3,22.1,33.9))
for y in [-25.5,1.5]:servo=servo.cut(cx(-16,y,28,4,2.0))
servo=servo.union(box(-19.6,-15.4,-23.6,-.4,21.75,34.25))
servo=servo.union(cx(-23.9,-6.65,28,4.3,4.8))
servo=servo.translate((-4,0,0))
for name in main[:4]:
    v=servo.intersect(parts[name]).val().Volume()
    assert v<1e-5,('servo-envelope',name,v)

# Horn is schematic; user's stock horn dimensions must be checked.
horn=cq.Workplane('YZ',origin=(-30,-6.65,28)).center(-6.5,0).slot2D(17,4).extrude(2)
horn=horn.rotate((-29,-6.65,28),(-28,-6.65,28),-4)
ref_plate=box(-25.8,25.8,-24.5,16,-3,0)
ref_plate=holes(ref_plate,[(-7,0),(7,0)],-4,5,d=3)
for x in [-20,20]:ref_plate=ref_plate.union(cz(x,11,0,5,9))
scene=cq.Assembly(name='REFERENCE_NOT_FOR_PRINT')
for name,col in zip(main,colors):scene.add(parts[name],name=name,color=cq.Color(col))
scene.add(servo,name='REF_FS90_envelope',color=cq.Color('#363b48'))
scene.add(horn,name='REF_stock_horn_13mm_ESTIMATE',color=cq.Color('#ededdf'))
scene.add(ref_plate,name='REF_carriage_front_PHOTO_ESTIMATE',color=cq.Color('#666b73'))
scene.save(str(OUT/'assembly_WITH_REFERENCES.step'))

validation['checks']={'printed_part_collisions':checks,'plunger_stroke_checked_mm':4,'servo_envelope_clear':True,'physical_fit_verified':False,'spring_and_horn_not_verified':True,'mount_hole_spacing_mm':'14 photo estimate; slots allow 8 to 20','flange_25x41':'not used as mounting surface; depth/orientation unverified'}
(OUT/'validation.json').write_text(json.dumps(validation,indent=2),encoding='utf-8')

def mesh(s):
    v,t=s.val().tessellate(.12)
    v=np.array([a.toTuple() for a in v]);return v,np.array(t)

def draw(ax,objects,elev,azim):
    allv=[]
    for s,col in objects:
        v,t=mesh(s);allv.append(v)
        tri=v[t]
        n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        n=n/np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-12)
        light=np.array([.3,-.5,.8]);light=light/np.linalg.norm(light)
        intensity=.48+.52*np.abs(n@light)
        rgba=np.tile(matplotlib.colors.to_rgba(col),(len(t),1))
        rgba[:,:3]*=intensity[:,None]
        pc=Poly3DCollection(tri,facecolors=rgba,linewidths=0,alpha=1,shade=False)
        ax.add_collection3d(pc)
    v=np.vstack(allv);lo=v.min(0);hi=v.max(0);mid=(hi+lo)/2;r=(hi-lo).max()*.55
    ax.set_xlim(mid[0]-r,mid[0]+r);ax.set_ylim(mid[1]-r,mid[1]+r);ax.set_zlim(mid[2]-r,mid[2]+r)
    ax.set_box_aspect((1,1,1));ax.view_init(elev,azim);ax.set_axis_off()

fig=plt.figure(figsize=(13,8),facecolor='#f5f5f2')
fig.suptitle('FS90 · механизм нажатия / V2 — примерочный комплект',fontsize=19,y=.96)
objects=[(parts[n],c) for n,c in zip(main,colors)]+[(servo,'#363b48'),(horn,'#dddacb'),(ref_plate,'#777d85')]
ax=fig.add_subplot(121,projection='3d');draw(ax,objects,25,-60);ax.set_title('Сборка со схематичным FS90',fontsize=13)
ax=fig.add_subplot(122,projection='3d');draw(ax,objects,22,125);ax.set_title('Вид с другой стороны',fontsize=13)
fig.text(.08,.12,'Бирюзовый — переходник    •    Оранжевый — держатель FS90\nСиний — направляющая    •    Красный — подвижный шток',fontsize=12,linespacing=1.7)
fig.text(.08,.045,'Штатная качалка и возвратная пружина не печатаются. Посадка на реальную каретку ещё не проверена.',fontsize=10,color='#555555')
fig.savefig(OUT/'preview_assembly.png',dpi=170);plt.close(fig)

fig=plt.figure(figsize=(14,8),facecolor='white')
fig.suptitle('Детали для печати · размеры в миллиметрах',fontsize=20)
labels=['01  Переходник','02  Проставка 6 мм','03  Держатель FS90','04  Направляющая Ø6,5','05  Шток Ø6','00A  Шаблон крепления']
for i,(name,label) in enumerate(zip(main+['00A_mount_test'],labels)):
    ax=fig.add_subplot(2,3,i+1,projection='3d');draw(ax,[(parts[name],colors[i%5])],30,-60)
    ax.set_title(label,fontsize=12)
fig.tight_layout(rect=[0,0,1,.94]);fig.savefig(OUT/'preview_parts.png',dpi=160);plt.close(fig)
print(json.dumps({'parts':len(parts),'all_geometry_checks_passed':True,'output':str(OUT)},ensure_ascii=False))
