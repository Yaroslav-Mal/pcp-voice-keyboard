"""CPU z-buffer rendering of exported STEP solids; no display server required."""
from pathlib import Path
import math
import cadquery as cq
import numpy as np
from PIL import Image, ImageDraw, ImageFont
P=Path(__file__).parent
triangles=[];face_colors=[]
def add_mesh(v,t,color):
    tri=v[t];n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-10)
    light=np.array([-.3,-.5,.8]);light/=np.linalg.norm(light)
    shade=.48+.52*np.abs(n@light)
    triangles.append(tri);face_colors.append(np.array(color)[None,:]*shade[:,None]*255)
def add_shape(shape,color):
    vv,tt=shape.tessellate(.13);add_mesh(np.array([v.toTuple() for v in vv]),np.array(tt),color)
def box(x0,x1,y0,y1,z0,z1):
    return cq.Workplane('XY').box(x1-x0,y1-y0,z1-z0).translate(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2)).val()
orange=(.95,.56,.16);red=(.87,.25,.17)
names=['01_over_beam_bracket','02_top_spacer','03_FS90_side_holder','04_plunger_guide','05_downward_plunger']
for name,col in zip(names,[orange,(.65,.7,.74),orange,orange,red]):add_shape(cq.importers.importStep(str(P/(name+'.step'))).val(),col)
scene=cq.importers.importStep(str(P/'assembly_WITH_REFERENCES.step'))
for s in scene.solids().vals():
    b=s.BoundingBox()
    if abs(b.xlen-51.6)<.01 and abs(b.zlen-3)<.01:add_shape(s,(.24,.28,.32))
    elif abs(b.xlen-27.3)<.01 and abs(b.ylen-32.6)<.01:add_shape(s,(.18,.49,.81))
    elif abs(b.xlen-2)<.01:add_shape(s,(.94,.95,.96))
add_shape(box(-65,65,-30,10,-45,-5),(.63,.67,.71))
add_shape(box(-67,59,-100,-25,-90,-87),(.26,.29,.33))
for x in range(-62,55,16):
    for y in range(-95,-30,16):add_shape(box(x,x+13,y,y+13,-87,-80),(.55,.59,.63))
# Illustrative spring tube, not an additional manufacturing model.
vv=[];tt=[];N=160;M=8
for i in range(N):
    t=i/(N-1);a=2*math.pi*5*t;c=np.array([-29+4*math.cos(a),-73.3+4*math.sin(a),-37-11*t])
    tangent=np.array([-4*math.sin(a)*10*math.pi,4*math.cos(a)*10*math.pi,-11.]);tangent/=np.linalg.norm(tangent)
    u=np.array([math.cos(a),math.sin(a),0]);v=np.cross(tangent,u)
    for j in range(M):vv.append(c+.45*(u*math.cos(j*2*math.pi/M)+v*math.sin(j*2*math.pi/M)))
    if i:
        for j in range(M):
            a0=(i-1)*M+j;b0=(i-1)*M+(j+1)%M;c0=i*M+j;d0=i*M+(j+1)%M;tt.extend([[a0,b0,c0],[b0,d0,c0]])
add_mesh(np.array(vv),np.array(tt),(.7,.73,.76))
tri=np.concatenate(triangles);colors=np.concatenate(face_colors).astype(np.uint8)
camera=np.array([-170.,-220.,110.]);target=np.array([-5.,-37.,-35.]);near=camera-target;near/=np.linalg.norm(near)
right=np.cross(-near,np.array([0.,0.,1.]));right/=np.linalg.norm(right);up=np.cross(near,right)
proj=np.stack([tri@right,-tri@up,tri@near],axis=-1)
W,H=1400,1120
lo=proj[:,:,:2].min(axis=(0,1));hi=proj[:,:,:2].max(axis=(0,1));scale=min((W-100)/(hi[0]-lo[0]),(H-80)/(hi[1]-lo[1]))
proj[:,:,:2]=(proj[:,:,:2]-(lo+hi)/2)*scale+np.array([W/2,H/2])
zbuf=np.full((H,W),-np.inf);rgb=np.full((H,W,3),255,dtype=np.uint8)
for p,col in zip(proj,colors):
    xmin=max(0,int(np.floor(p[:,0].min())));xmax=min(W-1,int(np.ceil(p[:,0].max())))
    ymin=max(0,int(np.floor(p[:,1].min())));ymax=min(H-1,int(np.ceil(p[:,1].max())))
    if xmin>xmax or ymin>ymax:continue
    x,y=np.meshgrid(np.arange(xmin,xmax+1)+.5,np.arange(ymin,ymax+1)+.5)
    x0,y0,z0=p[0];x1,y1,z1=p[1];x2,y2,z2=p[2];den=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
    if abs(den)<1e-8:continue
    a=((y1-y2)*(x-x2)+(x2-x1)*(y-y2))/den;b=((y2-y0)*(x-x2)+(x0-x2)*(y-y2))/den;c=1-a-b
    z=a*z0+b*z1+c*z2;zz=zbuf[ymin:ymax+1,xmin:xmax+1];mask=(a>=-1e-7)&(b>=-1e-7)&(c>=-1e-7)&(z>zz)
    zz[mask]=z[mask];rgb[ymin:ymax+1,xmin:xmax+1][mask]=col
im=Image.fromarray(rgb);canvas=Image.new('RGB',(W,1280),'white');canvas.paste(im,(0,60))
d=ImageDraw.Draw(canvas);f='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';font=ImageFont.truetype(f,34);small=ImageFont.truetype(f,22)
d.text((55,18),'V3 — шток вниз, сбоку от балки',font=font,fill='#25323a')
d.text((55,1190),'Изображение из STEP-моделей. Клавиатура и пружина показаны условно.',font=small,fill='#36434b')
d.text((55,1228),'Серый блок — место под балку; её реальные габариты пока не измерены.',font=small,fill='#36434b')
canvas.save(P/'preview_assembly.png');print('Saved preview_assembly.png')
