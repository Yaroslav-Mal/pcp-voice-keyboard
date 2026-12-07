from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.cad_deps'))
import numpy as np
import trimesh
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.colors import to_rgb
OUT=ROOT/'models'/'motor-mount'/'raised-v1'; WORK=OUT/'_build'
P=json.loads((OUT/'parameters.json').read_text())
plt.rcParams['font.family']='DejaVu Sans'
fig=plt.figure(figsize=(10.5,7.5),facecolor='#f7fafb')
ax=fig.add_axes([0.01,0.05,0.98,0.86],projection='3d',computed_zorder=False)
ax.set_facecolor('#f7fafb')
def drawmesh(path,color):
    m=trimesh.load_mesh(path)
    light=np.array([-.4,-.7,1.]);light/=np.linalg.norm(light)
    shade=np.clip(.7+.3*(m.face_normals@light),.35,1)
    colors=np.clip(shade[:,None]*np.array(to_rgb(color)),0,1)
    col=Poly3DCollection(m.triangles,facecolors=colors,edgecolors='none',zsort='average',rasterized=True)
    ax.add_collection3d(col)
for name,color in [('base_assembly','#327789'),('top_assembly','#60c4c4'),('pulley_reference','#d29b46')]:
    drawmesh(WORK/(name+'.stl'),color)
x=P['motor_axis_x']; z=P['motor_face_height']; w=P['motor_body_width']/2
vs=np.array([[x+i*w,j*w,z+k*34] for k in [0,1] for j in [-1,1] for i in [-1,1]])
for a,b in [(0,1),(0,2),(1,3),(2,3),(4,5),(4,6),(5,7),(6,7),(0,4),(1,5),(2,6),(3,7)]:
    ax.plot(*vs[[a,b]].T,color='#66717d',lw=1.2,linestyle='--',alpha=.8,zorder=6)
ax.plot([x,x],[0,0],[z-20,z],color='#d29b46',lw=3,zorder=3)
ax.text(x,0,z+36,'Мотор 42,3 × 42,3 × 34',ha='center',fontsize=10,color='#38414b')
ax.plot([0,0],[-44,44],[0,0],color='#168ad2',lw=2,zorder=6)
ax.text(-1,-44,0,'Синяя линия: x = 0',fontsize=9,color='#168ad2',ha='right')
ax.set_xlim(-30,68);ax.set_ylim(-50,50);ax.set_zlim(0,75)
ax.set_box_aspect((98,100,75));ax.view_init(elev=26,azim=-55);ax.set_axis_off()
fig.text(.055,.94,'Крепление Creality 42-34',fontsize=21,fontweight='bold',color='#173d4a')
fig.text(.057,.897,'ПРИМЕРОЧНАЯ МОДЕЛЬ  /  вал вниз  /  отступ корпуса 10 мм',fontsize=10.5,color='#576771')
fig.text(.055,.035,'Высота 32 мм выбрана предварительно. Плоскость ремня и посадку на механизм нужно проверить.',fontsize=10,color='#9b5a1c')
fig.savefig(OUT/'preview.png',dpi=190,bbox_inches=None)
plt.close(fig)

def outline_data(file,offset):
    m=trimesh.load_mesh(file);m.apply_translation(offset)
    upper=m.triangles[m.face_normals[:,2]>.9999]
    vmax=max(v[2] for t in upper for v in t)
    upper=np.array([t for t in upper if np.all(np.abs(t[:,2]-vmax)<.001)])
    edges={}
    for t in upper:
        for a,b in [(0,1),(1,2),(2,0)]:
            ends=tuple(sorted([tuple(np.round(t[a,:2],5)),tuple(np.round(t[b,:2],5))]))
            edges[ends]=edges.get(ends,0)+1
    return {'triangles':upper[:,:,:2].tolist(),'edges':[[list(a),list(b)] for (a,b),count in edges.items() if count==1]}
gauge=outline_data(OUT/'04_footprint_gauge.stl',[-25,-46,0])
plate=outline_data(OUT/'02_motor_plate.stl',[x-26,-31,0])
(WORK/'drawing_geometry.json').write_text(json.dumps({'base':gauge,'plate':plate}))
print(OUT/'preview.png')
