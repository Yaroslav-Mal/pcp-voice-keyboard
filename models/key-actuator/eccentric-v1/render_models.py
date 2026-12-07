from pathlib import Path
import os, sys, json
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[2];WORK=OUT/'_build'
os.environ.setdefault('MPLCONFIGDIR',str(WORK/'mpl_cache'))
sys.path.insert(0,str(ROOT/'.cad_deps'))
import numpy as np, trimesh, vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Circle,Polygon,FancyArrowPatch
P=json.loads((OUT/'parameters.json').read_text(encoding='utf-8'))
V=json.loads((OUT/'validation.json').read_text(encoding='utf-8'));D=V['derived']
parts=json.loads((WORK/'render_parts.json').read_text(encoding='utf-8'))

def render(filename,items,pos,focal,scale,size=(1300,1450)):
    renderer=vtk.vtkRenderer();renderer.SetBackground(.97,.98,.99)
    for item in items:
        m=trimesh.load_mesh(item['path']);offset=np.array(item.get('offset',[0,0,0]))
        pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.ascontiguousarray(m.vertices+offset),deep=True))
        ids=np.column_stack([np.full(len(m.faces),3),m.faces]).astype(np.int64).ravel()
        cells=vtk.vtkCellArray();cells.SetCells(len(m.faces),numpy_to_vtkIdTypeArray(ids,deep=True))
        poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetPolys(cells)
        normals=vtk.vtkPolyDataNormals();normals.SetInputData(poly);normals.SetFeatureAngle(35);normals.Update()
        mapper=vtk.vtkPolyDataMapper();mapper.SetInputConnection(normals.GetOutputPort())
        actor=vtk.vtkActor();actor.SetMapper(mapper);p=actor.GetProperty()
        p.SetColor(*item['color']);p.SetAmbient(.3);p.SetDiffuse(.7);p.SetSpecular(.13);p.SetSpecularPower(25)
        renderer.AddActor(actor)
    cam=renderer.GetActiveCamera();cam.SetPosition(*pos);cam.SetFocalPoint(*focal);cam.SetViewUp(0,0,1)
    cam.ParallelProjectionOn();cam.SetParallelScale(scale)
    window=vtk.vtkRenderWindow();window.SetOffScreenRendering(1);window.AddRenderer(renderer)
    window.SetSize(*size);window.SetMultiSamples(8);window.Render()
    capture=vtk.vtkWindowToImageFilter();capture.SetInput(window);capture.SetInputBufferTypeToRGB();capture.ReadFrontBufferOff();capture.Update()
    writer=vtk.vtkPNGWriter();writer.SetFileName(str(filename));writer.SetInputConnection(capture.GetOutputPort());writer.Write();window.Finalize()

render(WORK/'assembly_iso.png',parts,(230,320,155),(0,2,-34),108)
render(WORK/'assembly_front.png',parts,(0,450,-30),(0,0,-30),103)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12})
fig=plt.figure(figsize=(15,10),facecolor='#f7fafc')
for rect,file in [([.01,.09,.48,.78],'assembly_iso.png'),([.50,.09,.30,.78],'assembly_front.png')]:
    ax=fig.add_axes(rect);ax.imshow(plt.imread(WORK/file));ax.axis('off')
fig.text(.04,.95,'Длинный палец с эксцентриком — V1',fontsize=25,fontweight='bold',color='#16354b')
fig.text(.04,.91,'Реальные CAD-модели • цельный палец без накладки и ролика • без датчика',fontsize=13,color='#536575')
fig.text(.80,.80,'Состав',fontsize=16,fontweight='bold',color='#16354b')
fig.text(.80,.75,'Синий — корпус\nСерый — палец\nОранжевый — диск\nЧёрный — мягкий торец',fontsize=11,linespacing=1.8,color='#334c60',va='top')
fig.text(.80,.51,'Основные размеры',fontsize=13,fontweight='bold',color='#16354b')
fig.text(.80,.46,'Крепление: 14 мм\nХод: до 5 мм\nШток: 12 × 12 мм\nНаправляющие: 68 мм\nДиск: Ø28 мм',fontsize=11,linespacing=1.8,color='#334c60',va='top')
fig.text(.80,.23,'Регулировка снизу:\nМ5 × 50 + контргайка\nМягкий колпачок —\nнеобязательная деталь',fontsize=10,linespacing=1.6,color='#334c60',va='top')
fig.text(.04,.055,'До стола: 150 мм. Номинально до клавиш: 125 мм; наконечник настраивается под клавиатуру.',fontsize=12,color='#334c60')
fig.text(.04,.025,'Примерочная версия: сначала шаблоны. Мотор, пружина и крепёж на рисунке — справочные тела.',fontsize=11,color='#a46627')
fig.savefig(OUT/'preview.png',dpi=150);plt.close(fig)

# Dimension sheet based on exact CAD coordinates, not generated artwork.
fig,axs=plt.subplots(1,3,figsize=(17,10),gridspec_kw={'width_ratios':[1.1,1.2,1]},facecolor='white')
for ax in axs:ax.set_aspect('equal');ax.axis('off')
def dim(ax,a,b,label,offset=(0,0),color='#326989'):
    aa=np.array(a)+offset;bb=np.array(b)+offset
    ax.plot([a[0],aa[0]],[a[1],aa[1]],color=color,lw=.7)
    ax.plot([b[0],bb[0]],[b[1],bb[1]],color=color,lw=.7)
    ax.annotate('',xy=aa,xytext=bb,arrowprops={'arrowstyle':'<->','color':color,'lw':1})
    mid=(aa+bb)/2
    ax.text(mid[0]+(2 if aa[0]==bb[0] else 0),mid[1]+(2 if aa[1]==bb[1] else 0),label,
      rotation=90 if aa[0]==bb[0] else 0,ha='left' if aa[0]==bb[0] else 'center',va='center',fontsize=10,color=color)
blue='#acd0ea';gray='#b9c2cb';orange='#f2a444'
ax=axs[0];ax.set_title('Вид спереди · мм',fontsize=15,pad=18)
ax.add_patch(Rectangle((-25,6),50,56,facecolor=blue,edgecolor='#284b65'))
ax.add_patch(Rectangle((-14,-84),28,90,facecolor=blue,edgecolor='#284b65'))
ax.add_patch(Rectangle((-6,-96),12,114.5,facecolor=gray,edgecolor='#46515a'))
for z in [-16,-84]:ax.add_patch(Rectangle((-17,z),34,12,facecolor=blue,edgecolor='#284b65'))
ax.add_patch(Rectangle((-16,17.5),32,6,facecolor=gray,edgecolor='#46515a'))
ax.add_patch(Circle((0,37.5),14,facecolor=orange,edgecolor='#84581e'))
ax.plot(0,35,'k+',ms=9)
for x in [-15.5,15.5]:
    for z in [19.5,50.5]:ax.add_patch(Circle((x,z),1.7,fill=False,ec='#34485a'))
ax.add_patch(Rectangle((-25,0),50,6,facecolor=blue,edgecolor='#284b65'))
ax.plot([-40,44],[0,0],'--',color='#738796',lw=.8)
ax.plot([-2.5,2.5],[-118,-118],color='#687786',lw=4)
ax.add_patch(Rectangle((-2.5,-118),5,22,facecolor=gray,edgecolor='#46515a'))
ax.add_patch(Rectangle((-6.5,-124),13,6,facecolor='#323b43'))
ax.plot([-35,35],[-125,-125],color='#4c7a4c',lw=1.4)
ax.text(0,-132,'Верх клавиш (условно)',ha='center',fontsize=9,color='#4c7a4c')
ax.plot([-35,35],[-150,-150],color='#5c4a3c',lw=2)
ax.text(0,-157,'Стол',ha='center',fontsize=10,color='#5c4a3c')
dim(ax,(-25,0),(-25,-150),'150 — измерено',(-25,0))
dim(ax,(17,-10),(17,-78),'68',(22,0))
dim(ax,(-25,62),(25,62),'50',(0,10))
ax.set_xlim(-65,67);ax.set_ylim(-165,88)

ax=axs[1];ax.set_title('Крепление и мотор · мм',fontsize=15,pad=18)
ax.add_patch(Rectangle((-25,-34),50,40,facecolor='#e8f1f8',edgecolor='#284b65'))
for x in [-7,7]:
    # slot length 7.5, width 5.5, centre segment 2
    a=np.linspace(-np.pi/2,np.pi/2,24);b=np.linspace(np.pi/2,3*np.pi/2,24)
    pts=np.vstack([np.column_stack([x+1+2.75*np.cos(a),-16+2.75*np.sin(a)]),np.column_stack([x-1+2.75*np.cos(b),-16+2.75*np.sin(b)])])
    ax.add_patch(Polygon(pts,closed=True,facecolor='white',edgecolor='#284b65'))
    ax.plot(x,-16,'+',color='#284b65')
dim(ax,(-7,-16),(7,-16),'14',(0,-27))
dim(ax,(-25,6),(25,6),'50',(0,9))
dim(ax,(25,-34),(25,6),'40',(12,0))
ax.text(0,-53,'2 паза 7,5 × 5,5\nПод отверстия каретки Ø5,3\n19,3 − 5,3 = 14 мм',ha='center',va='top',fontsize=11,linespacing=1.6)
ax.add_patch(Rectangle((-25,-144),50,56,facecolor='#e8f1f8',edgecolor='#284b65'))
ax.add_patch(Circle((0,-115),11.5,fill=False,ec='#284b65'))
for x in [-15.5,15.5]:
    for z in [-130.5,-99.5]:ax.add_patch(Circle((x,z),1.7,fill=False,ec='#284b65'))
dim(ax,(-15.5,-99.5),(15.5,-99.5),'31*',(0,17))
ax.text(0,-153,'4 отверстия Ø3,4; центр Ø23\n* Проверить на своём моторе',ha='center',va='top',fontsize=10,linespacing=1.5)
ax.set_xlim(-38,52);ax.set_ylim(-180,26)

ax=axs[2];ax.set_title('Диск и регулировка · мм',fontsize=15,pad=18)
ax.add_patch(Circle((0,28),14,facecolor=orange,edgecolor='#84581e'))
ax.add_patch(Circle((0,25.5),2.6,facecolor='white',edgecolor='#84581e'))
ax.plot(0,28,'+',color='#84581e')
dim(ax,(-14,28),(14,28),'Ø28',(0,22))
ax.text(0,7,'Смещение оси: 2,5\nПолный ход: 5\nОтверстие вала: Ø5,2*\nТолщина диска: 8',ha='center',va='top',fontsize=11,linespacing=1.7)
ax.text(0,-43,'Длина печатного пальца: 119,5\nСечение: 12 × 12\nНаправляющие: 12,6 × 12,6\nЗазор: 0,3 на сторону',ha='center',va='top',fontsize=11,linespacing=1.7)
ax.text(0,-98,'Винт М5 × 50, полная резьба\nВысота клавиш над столом:\n15–40 (регулируется)\nВ модели: 25 (допущение)\nЗазор до клавиши: 1',ha='center',va='top',fontsize=11,linespacing=1.7)
ax.set_xlim(-50,50);ax.set_ylim(-160,60)
fig.suptitle('V1 · Основные размеры и допущения',fontsize=23,fontweight='bold',color='#16354b',y=.98)
fig.text(.05,.027,'Монтажная плоскость: z = 0. Высота клавиатуры и посадка мотора требуют примерки. Размеры не снимать с изображения.',fontsize=11,color='#805326')
fig.subplots_adjust(left=.03,right=.97,bottom=.09,top=.89,wspace=.30)
fig.savefig(OUT/'dimensions.png',dpi=160);plt.close(fig)
print('Rendered preview.png and dimensions.png',flush=True)
