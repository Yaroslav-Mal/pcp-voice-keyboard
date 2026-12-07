from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.cad_deps'))
import numpy as np, trimesh, cadquery as cq
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from matplotlib.patches import Rectangle,Polygon,FancyArrowPatch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
OUT=ROOT/'models'/'motor-mount'/'flush-v2';WORK=OUT/'_build'
P=json.loads((OUT/'parameters.json').read_text());mx=P['motor_center_x']
parts=json.loads((WORK/'render_parts.json').read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
fig=plt.figure(figsize=(15,8),facecolor='#f8fafb')
ax=fig.add_axes([.005,.1,.58,.73],projection='3d');ax.set_facecolor('#f8fafb')
tris=[];cols=[]
vtk_models=[]
light=np.array([-.8,-.3,1]);light/=np.linalg.norm(light)
def add_mesh(m,color):
    vtk_models.append((m,color))
    shade=np.clip(.72+.28*(m.face_normals@light),.4,1)
    tris.extend(m.triangles);cols.extend(np.clip(shade[:,None]*np.array(color),0,1))
for p in parts.values():add_mesh(trimesh.load_mesh(p['path']),p['color'])
def add_shape(shape,color):
    v,f=shape.val().tessellate(.1,.15)
    m=trimesh.Trimesh(vertices=[q.toTuple() for q in v],faces=f,process=False)
    add_mesh(m,color)
# Simplified metal support, opening shown only to explain shaft passage.
plate=cq.Workplane('XY').box(75,100,3,centered=(True,True,False)).translate((-30,0,-3))
plate=plate.cut(cq.Workplane('XY').center(mx,0).circle(12).extrude(-4))
add_shape(plate,(.22,.24,.26))
for x,y in P['anchor_centers']:
    wheel=cq.Workplane('XZ').polyline([(2.5,-5.5),(12,-5.5),(12,-3),(10,0),(12,3),(12,5.5),(2.5,5.5)]).close().revolve(360,(0,0),(0,1)).translate((x,y,-16))
    add_shape(wheel,(.11,.12,.14))
    axle=cq.Workplane('XY').circle(2.5).extrude(30).translate((x,y,-22))
    head=cq.Workplane('XY').circle(5).extrude(4).translate((x,y,7))
    add_shape(axle.union(head),(.6,.62,.64))
col=Poly3DCollection(np.array(tris),facecolors=np.array(cols),edgecolors='none',antialiased=False,zsort='average')
ax.add_collection3d(col)
ax.set_xlim(-72,15);ax.set_ylim(-54,54);ax.set_zlim(-26,47)
ax.set_box_aspect((87,108,73));ax.view_init(elev=19,azim=-143);ax.set_axis_off()
ax.text(mx,0,47,'Прижим сверху',ha='center',color='#24656b',fontsize=11)
# Use a depth-buffered CAD render to avoid painter-order artifacts on the clamp.
renderer=vtk.vtkRenderer();renderer.SetBackground(248/255,250/255,251/255)
for mesh,color in vtk_models:
    pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.ascontiguousarray(mesh.vertices),deep=True))
    indices=np.column_stack([np.full(len(mesh.faces),3),mesh.faces]).astype(np.int64).ravel()
    cells=vtk.vtkCellArray();cells.SetCells(len(mesh.faces),numpy_to_vtkIdTypeArray(indices,deep=True))
    poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetPolys(cells)
    normals=vtk.vtkPolyDataNormals();normals.SetInputData(poly);normals.SetFeatureAngle(40);normals.Update()
    mapper=vtk.vtkPolyDataMapper();mapper.SetInputConnection(normals.GetOutputPort())
    actor=vtk.vtkActor();actor.SetMapper(mapper)
    actor.GetProperty().SetColor(*color);actor.GetProperty().SetAmbient(.28);actor.GetProperty().SetDiffuse(.72);actor.GetProperty().SetSpecular(.12);actor.GetProperty().SetSpecularPower(22)
    renderer.AddActor(actor)
cam=renderer.GetActiveCamera();cam.SetPosition(-170,-170,82);cam.SetFocalPoint(-28,0,9);cam.SetViewUp(0,0,1);cam.ParallelProjectionOn();cam.SetParallelScale(65)
window=vtk.vtkRenderWindow();window.AddRenderer(renderer);window.SetOffScreenRendering(1);window.SetSize(1300,1050);window.SetMultiSamples(8);window.Render()
capture=vtk.vtkWindowToImageFilter();capture.SetInput(window);capture.SetInputBufferTypeToRGB();capture.ReadFrontBufferOff();capture.Update()
writer=vtk.vtkPNGWriter();writer.SetFileName(str(WORK/'cad_render.png'));writer.SetInputConnection(capture.GetOutputPort());writer.Write();window.Finalize()
ax.remove();ax=fig.add_axes([.005,.1,.59,.74]);ax.imshow(plt.imread(WORK/'cad_render.png'));ax.axis('off')

ax2=fig.add_axes([.61,.19,.36,.56]);ax2.set_facecolor('#f8fafb');ax2.set_aspect('equal');ax2.axis('off')
ax2.set_xlim(-10,112);ax2.set_ylim(-29,52)
# Side elevation: positions show vertical relationship, not the real belt route.
ax2.add_patch(Rectangle((-7,-3),119,3,facecolor='#303b43'))
ax2.add_patch(Rectangle((35,-3),16,3,facecolor='#f8fafb'))
ax2.add_patch(Rectangle((20,0),42.3,34,facecolor='#252e36',edgecolor='#17252c',lw=1))
ax2.add_patch(Rectangle((20,0),42.3,7,facecolor='#b5bdc3'))
ax2.add_patch(Rectangle((20,27),42.3,7,facecolor='#b5bdc3'))
ax2.text(41.15,16,'МОТОР',ha='center',va='center',color='white',fontsize=12,fontweight='bold')
ax2.add_patch(Rectangle((12.15,34),58,6,facecolor='#43b8b1'))
ax2.add_patch(Rectangle((39.15,-20),4,20,facecolor='#adb5ba'))
ax2.add_patch(Rectangle((33.15,-20.5),16,1,facecolor='#aa782b'))
ax2.add_patch(Rectangle((34.8,-19.5),12.7,7,facecolor='#dca147'))
ax2.add_patch(Rectangle((33.15,-12.5),16,1,facecolor='#aa782b'))
for xx in np.arange(35.5,47,1.5):ax2.plot([xx,xx],[-19.5,-12.5],color='#8c621f',lw=.6)
ax2.add_patch(Polygon([(79,-10.5),(103,-10.5),(103,-13),(101,-16),(103,-19),(103,-21.5),(79,-21.5),(79,-19),(81,-16),(79,-13)],closed=True,facecolor='#252e36'))
ax2.add_patch(Rectangle((89,-10.5),4,10.5,facecolor='#adb5ba'))
ax2.plot([28,110],[-16,-16],'--',color='#dc6f32',lw=1.5)
ax2.annotate('Контакт с металлом\nПроставка = 0 мм',xy=(23,0),xytext=(-9,15),fontsize=9,color='#173d4a',arrowprops={'arrowstyle':'->','color':'#173d4a'},ha='left',bbox={'boxstyle':'round,pad=.3','facecolor':'#f8fafb','edgecolor':'none'})
ax2.plot([72.3,72.3],[0,26],color='#1598dc',lw=1.7)
ax2.text(75,22,'Синяя\nлиния',color='#1598dc',fontsize=9)
ax2.annotate('',xy=(62.3,10),xytext=(72.3,10),arrowprops={'arrowstyle':'<->','color':'#1598dc','lw':1})
ax2.text(67.3,13,'10 мм',ha='center',fontsize=8,color='#1598dc')
ax2.text(41.15,-27,'Шкив',ha='center',color='#93651f',fontsize=11)
ax2.text(91,-27,'Колесо',ha='center',color='#173d4a',fontsize=11)
ax2.text(53,47,'Высота сохраняется',ha='center',fontsize=15,color='#173d4a',fontweight='bold')
fig.text(.047,.925,'Исправленное крепление: мотор остаётся на площадке',fontsize=22,fontweight='bold',color='#173d4a')
fig.text(.048,.875,'Мотор слева от синей линии  •  Боковой зазор 10 мм  •  Под корпусом нет печатного дна',fontsize=12,color='#536a75')
fig.text(.64,.18,'Уровень шкива принят по вашей примерке:\nторец корпуса прижат к чёрной плоскости.',fontsize=11,color='#536a75',linespacing=1.5)
fig.text(.047,.075,'Бирюзовое — печатная обойма и прижим. Металлическая площадка показана условно.',fontsize=11,color='#536a75')
fig.text(.047,.035,'Путь ремня здесь не показан: обычный контур вокруг V-колёс пересекается с профилем.',fontsize=11,color='#a95c26')
fig.savefig(OUT/'corrected_assembly.png',dpi=175)
plt.close(fig)
print(OUT/'corrected_assembly.png')
