from pathlib import Path
import numpy as np
import cadquery as cq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

root=Path(__file__).resolve().parent
shape=cq.importers.importStep(str(root/'stand_DRAFT_H100_W40.step')).val()
verts, faces=shape.tessellate(0.12)
v=np.array([q.toTuple() for q in verts])
tri=v[np.array(faces)]
n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-9)
light=np.array([-0.4,-0.5,0.8]);light/=np.linalg.norm(light)
shade=.48+.52*np.maximum(n@light,0)
colors=np.clip(shade[:,None]*np.array([1.,.45,.12]),0,1)
fig=plt.figure(figsize=(12,7),facecolor='#faf9f6')
ax=fig.add_axes([0.01,0.1,.62,.78],projection='3d')
ax.add_collection3d(Poly3DCollection(tri,facecolors=colors,edgecolors='none',antialiased=False))
ax.set(xlim=(-50,50),ylim=(-50,50),zlim=(0,120))
ax.set_box_aspect((100,100,120));ax.view_init(elev=29,azim=-55)
ax.set_axis_off();ax.set_facecolor('#faf9f6')
from matplotlib.patches import Rectangle, Polygon
ax2=fig.add_axes([.69,.52,.25,.27])
ax2.add_patch(Rectangle((-45,-45),90,90,facecolor='#eed8c4',edgecolor='#bb9d82',linestyle='--'))
ax2.add_patch(Rectangle((-34,-34),68,68,facecolor='#e97722',edgecolor='#73390e',linewidth=1.4))
ax2.add_patch(Polygon([(-30,-30),(34,-30),(34,10.6),(10.6,10.6),(10.6,34),(-30,34)],
                     closed=True,facecolor='#ffc38b',edgecolor='#73390e',linewidth=1.2))
ax2.set(xlim=(-48,48),ylim=(-48,48));ax2.set_aspect('equal');ax2.set_axis_off()
fig.text(.055,.94,'Пластиковая угловая стойка · V1',fontsize=22,weight='bold',color='#20252b')
fig.text(.055,.9,'Вид реальной CAD-модели · черновые размеры',fontsize=12,color='#60666b')
fig.text(.69,.82,'Гнездо сверху',fontsize=13,weight='bold')
fig.text(.66,.31,'До низа рамы: 100 мм\nОбщая высота: 112 мм\nПодошва: 90 × 90 мм\nШирина паза: 40,6 мм\nГлубина посадки: 12 мм',fontsize=13,linespacing=1.6)
fig.text(.055,.045,'Размеры профиля и требуемая высота пока не подтверждены замерами.',fontsize=12,color='#a54c22')
fig.savefig(root/'model_preview.png',dpi=160)
