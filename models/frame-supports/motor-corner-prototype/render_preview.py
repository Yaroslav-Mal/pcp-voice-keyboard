"""Software depth-buffer preview of exact CAD triangles; no image generation.
The gray/black motor is a simplified reference, not part of the print file.
"""
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cadquery as cq
from build_motor_stand import P,dimensions,box

ROOT=Path(__file__).resolve().parent
stand=cq.importers.importStep(str(ROOT/'motor_stand_v2.step'))
d=dimensions()

def mesh(obj,color):
    vv,ff=obj.val().tessellate(.12)
    return np.array([v.toTuple() for v in vv])[np.array(ff)],np.array(color)

def cylinder(r,z,h,cx=None,cy=None):
    return (cq.Workplane('XY').circle(r).extrude(h)
            .translate((d['cx'] if cx is None else cx,d['cy'] if cy is None else cy,z)))

def motor_meshes():
    p=P;w=p['motor_width_mm'];md=p['motor_depth_mm'];z=d['seat_z'];h=p['motor_height_mm']
    x=d['cx']-w/2;y=d['cy']-md/2
    bottom=box(x,y,z,w,md,5)
    body=box(x,y,z+5,w,md,h-10)
    top=box(x,y,d['top_z']-5,w,md,5)
    for dx in [-15.5,15.5]:
        for dy in [-15.5,15.5]:
            top=top.cut(cylinder(1.6,d['top_z']-3,4,d['cx']+dx,d['cy']+dy))
    connector=box(d['cx']-10,d['cy']-md/2-7,z+1,20,7.3,8)
    connector=connector.cut(box(d['cx']-8,d['cy']-md/2-7.2,z+3,16,4,4))
    parts=[(bottom,(150,154,158)),(body,(42,45,49)),(top,(187,192,198)),
           (cylinder(11,d['top_z'],2),(164,170,176)),
           (cylinder(2.5,d['top_z'],18),(178,184,191)),
           (cylinder(9,d['top_z']+17,1),(44,47,52)),
           (cylinder(6.7,d['top_z']+18,8),(35,38,43)),
           (cylinder(9,d['top_z']+26,1),(44,47,52)),
           (connector,(226,223,210))]
    for angle in np.linspace(0,2*math.pi,20,endpoint=False):
        q=(cq.Workplane('XY').box(1.1,1.2,8)
           .translate((6.8,0,d['top_z']+22))
           .rotate((0,0,0),(0,0,1),math.degrees(angle))
           .translate((d['cx'],d['cy'],0)))
        parts.append((q,(45,48,52)))
    return [mesh(a,b) for a,b in parts]

def render(items,size,target,scale):
    width,height=size
    rgb=np.full((height,width,3),(246,246,243),dtype=np.uint8)
    depth=np.full((height,width),-np.inf)
    n=np.array([1.1,-1.7,1.2]);n/=np.linalg.norm(n)
    right=np.cross([0,0,1],n);right/=np.linalg.norm(right)
    up=np.cross(n,right)
    light=np.array([-1.,-2.,4.]);light/=np.linalg.norm(light)
    for triangles,color in items:
        for tri in triangles:
            normal=np.cross(tri[1]-tri[0],tri[2]-tri[0])
            normal/=max(np.linalg.norm(normal),1e-12)
            if normal@n<=1e-8:continue
            q=tri-np.array(target)
            screen=np.column_stack((q@right*scale+width/2,-q@up*scale+height/2,q@n))
            xmin=max(0,int(np.floor(screen[:,0].min())))
            xmax=min(width-1,int(np.ceil(screen[:,0].max())))
            ymin=max(0,int(np.floor(screen[:,1].min())))
            ymax=min(height-1,int(np.ceil(screen[:,1].max())))
            if xmin>xmax or ymin>ymax:continue
            a,b,c=screen
            det=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
            if abs(det)<1e-8:continue
            yy,xx=np.mgrid[ymin:ymax+1,xmin:xmax+1]
            xx=xx+.5; yy=yy+.5
            wa=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/det
            wb=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/det
            wc=1-wa-wb
            zz=wa*a[2]+wb*b[2]+wc*c[2]
            sub=depth[ymin:ymax+1,xmin:xmax+1]
            mask=(wa>=-1e-7)&(wb>=-1e-7)&(wc>=-1e-7)&(zz>sub)
            shade=.5+.5*max(0,normal@light)
            shade+=.07*max(0,normal@n)
            patch=rgb[ymin:ymax+1,xmin:xmax+1]
            patch[mask]=np.clip(color*shade,0,255).astype(np.uint8)
            sub[mask]=zz[mask]
    return Image.fromarray(rgb)

white=(220,224,227)
print_mesh=mesh(stand,white)
left=render([print_mesh],(950,850),(20,0,58),5.1)
right=render([print_mesh]+motor_meshes(),(850,630),(22,-2,93),6.0)
canvas=Image.new('RGB',(1900,1180),(246,246,243))
canvas.paste(left,(10,215));canvas.paste(right,(1020,180))
draw=ImageDraw.Draw(canvas)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def text(x,y,s,size=28,b=False,fill='#283139'):
    draw.text((x,y),s,font=ImageFont.truetype(bold if b else font,size),fill=fill)
text(65,35,'Стойка с карманом под двигатель · V2',42,True)
text(65,100,'Точная геометрия CAD-модели. Серый мотор показан условно.',25,fill='#616a70')
text(70,160,'Одна цельная деталь для печати',27,True)
text(1070,170,'Мотор установлен валом вверх',27,True)
text(1080,840,'Карман: 42,8 × 42,8 мм',27)
text(1080,885,'Глубина: 33,07 мм',27)
text(1080,930,'Открытый вырез спереди: 28 мм',27)
text(1080,975,'Высота площадки: 100 мм',27)
text(65,1090,'Вырез доходит ниже дна кармана: разъём и фишка выходят наружу.',26)
text(65,1135,'STL и STEP содержат только стойку. Положение ремня проверяется при сборке.',23,fill='#666d72')
canvas.save(ROOT/'motor_stand_v2_preview.png')
print('Rendered exact CAD preview')
