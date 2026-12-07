from pathlib import Path
import sys,json,os
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[2];WORK=OUT/'_build'
os.environ.setdefault('MPLCONFIGDIR',str(WORK/'mpl_cache'))
sys.path.insert(0,str(ROOT/'.cad_deps'))
import numpy as np, trimesh, vtk, cadquery as cq
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Circle
P=json.loads((OUT/'parameters.json').read_text());V=json.loads((OUT/'validation.json').read_text());pitch=V['derived']['mount_pitch']

def render(file,items,pos,focal,scale,size=(1100,1450)):
    ren=vtk.vtkRenderer();ren.SetBackground(.97,.98,.99)
    for item in items:
        m=trimesh.load_mesh(item['path'])
        pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.ascontiguousarray(m.vertices),deep=True))
        ids=np.column_stack([np.full(len(m.faces),3),m.faces]).astype(np.int64).ravel()
        cells=vtk.vtkCellArray();cells.SetCells(len(m.faces),numpy_to_vtkIdTypeArray(ids,deep=True))
        poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetPolys(cells)
        n=vtk.vtkPolyDataNormals();n.SetInputData(poly);n.SetFeatureAngle(35);n.Update()
        mapper=vtk.vtkPolyDataMapper();mapper.SetInputConnection(n.GetOutputPort())
        a=vtk.vtkActor();a.SetMapper(mapper);a.GetProperty().SetColor(*item['color'])
        a.GetProperty().SetAmbient(.3);a.GetProperty().SetDiffuse(.7);ren.AddActor(a)
    c=ren.GetActiveCamera();c.SetPosition(*pos);c.SetFocalPoint(*focal);c.SetViewUp(0,0,1)
    c.ParallelProjectionOn();c.SetParallelScale(scale)
    win=vtk.vtkRenderWindow();win.SetOffScreenRendering(1);win.AddRenderer(ren);win.SetSize(*size);win.SetMultiSamples(8);win.Render()
    f=vtk.vtkWindowToImageFilter();f.SetInput(win);f.SetInputBufferTypeToRGB();f.ReadFrontBufferOff();f.Update()
    w=vtk.vtkPNGWriter();w.SetFileName(str(file));w.SetInputConnection(f.GetOutputPort());w.Write();win.Finalize()

items=json.loads((WORK/'render_parts.json').read_text())
render(WORK/'body_rear_iso.png',[i for i in items if i['name']=='body'],(190,-260,125),(0,0,-12),87)
render(OUT/'assembly_preview.png',items,(240,340,130),(0,0,-33),106)
body=cq.importers.importStep(str(OUT/'01_body.step'))
slab=cq.Workplane('XY').box(120,120,.1,centered=(True,True,False)).translate((0,0,3))
slice=body.intersect(slab)
verts,faces=slice.val().tessellate(.02,.05)
coords=np.array([v.toTuple() for v in verts]);tri=coords[np.array(faces)]
tri=tri[np.all(np.isclose(tri[:,:,2],3.1,atol=1e-5),axis=1)]
assert len(tri)>0
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12})
fig=plt.figure(figsize=(14,10),facecolor='#f7fafc')
ax=fig.add_axes([.015,.12,.48,.74]);ax.imshow(plt.imread(WORK/'body_rear_iso.png'));ax.axis('off')
ax=fig.add_axes([.55,.37,.40,.45]);ax.set_aspect('equal');ax.axis('off')
ax.add_collection(PolyCollection(tri[:,:,:2],facecolors='#71a5d0',edgecolors='none'))
ax.set_xlim(-34,36);ax.set_ylim(-43,20)
for x in [-pitch/2,pitch/2]:
    ax.add_patch(Circle((x,-25),3,fill=False,ec='#19384e',lw=1.4))
    ax.plot(x,-25,'+',color='#19384e')
    ax.add_patch(Circle((x,-16),2.75,fill=False,ec='#bc7c47',ls='--',lw=1.2))
    ax.annotate('',xy=(x,-25),xytext=(x,-16),arrowprops={'arrowstyle':'->','color':'#bc7c47','lw':1.5})
ax.text(1,-19,'9 мм',color='#996029',fontsize=12,ha='center',bbox={'facecolor':'#f7fafc','edgecolor':'none','pad':1})
ax.annotate('',xy=(-pitch/2,-38),xytext=(pitch/2,-38),arrowprops={'arrowstyle':'<->','color':'#19384e'})
for x in [-pitch/2,pitch/2]:ax.plot([x,x],[-25,-39],color='#19384e',lw=.7)
ax.text(0,-42,'14,05 мм между центрами',ha='center',color='#19384e',fontsize=11)
ax.text(0,15,'К ПАЛЬЦУ ↑',ha='center',color='#19384e',fontsize=11)
ax.annotate('Вырезы возле\nколёсного крепежа',xy=(11,-14),xytext=(35,-5),ha='right',va='bottom',fontsize=10,color='#19384e',arrowprops={'arrowstyle':'->','color':'#19384e'})
fig.text(.04,.95,'Исправленный корпус V2',fontsize=25,fontweight='bold',color='#16354b')
fig.text(.04,.905,'Посадка на выступы Ø5,32 мм • отверстия сдвинуты от пальца на 9 мм',fontsize=14,color='#536575')
fig.text(.55,.835,'Монтажная площадка · вид сверху',fontsize=14,color='#16354b',fontweight='bold')
fig.text(.55,.31,'Проходы Ø6,0 мм + заход снизу Ø7,2 мм\nЗадняя опора сужена до 26 мм\nПунктиром отмечено старое положение отверстий',fontsize=12,linespacing=1.7,color='#334c60',va='top')
fig.text(.04,.075,'Перепечатать только корпус. Палец, диск и мягкий наконечник совместимы с V1.',fontsize=13,color='#16354b')
fig.text(.04,.035,'Расположение колёс оценено по фото: зазоры проверены в условной модели и требуют реальной примерки.',fontsize=11,color='#9a682e')
fig.savefig(OUT/'changes_preview.png',dpi=160);plt.close(fig)
print('Rendered changes_preview.png and assembly_preview.png')
