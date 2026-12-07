from pathlib import Path
import json, math, zipfile, shutil, csv
import cadquery as cq
from cadquery import exporters, importers
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent if HERE.name=='source' else HERE/'outputs'/'solidworks_parts_v1'
for folder in ['STEP','STL','source','preview']:(ROOT/folder).mkdir(parents=True,exist_ok=True)
PARAMS={
 'plate_width':90.,'plate_height':65.,'plate_thickness':6.,'plate_corner_radius':4.,
 'plate_slot_length':20.,'plate_slot_width':3.5,'plate_slot_x':45.,'plate_slot_z':[17.5,47.5],
 'guide_width':24.,'guide_height':60.,'guide_back_thickness':4.,'guide_projection':20.,'guide_boss_height':8.,
 'rod_diameter':6.,'guide_bore':6.4,'clamp_bore':6.2,'m3_clearance':3.4,
 'guide_mount_x':12.,'guide_mount_z':[15.,45.],
 'servo_ASSUMED_body_width':24.,'servo_ASSUMED_body_depth':13.,'servo_ASSUMED_body_height':24.,'servo_clearance_per_side':0.3,
 'servo_ASSUMED_mount_pitch':28.,'servo_ASSUMED_mount_hole':2.4,
 'portal_ASSUMED_m4_clearance':4.5,'switch_ASSUMED_hole_pitch':9.5,
 'NOTES':'All millimetres. ASSUMED dimensions must be measured before printing. Ender carriage holes intentionally absent.'}
PARAMFILE=ROOT/'source/parameters.json'
if PARAMFILE.exists():
 PARAMS.update(json.loads(PARAMFILE.read_text()))
else:PARAMFILE.write_text(json.dumps(PARAMS,ensure_ascii=False,indent=2))
P=PARAMS
def box(x,y,z,w,d,h):return cq.Workplane('XY').box(w,d,h,centered=False).translate((x,y,z))
def cylinder(x,y,z,r,h,axis=(0,0,1)):
 return cq.Workplane(obj=cq.Solid.makeCylinder(r,h,cq.Vector(x,y,z),cq.Vector(*axis)))
def slot_y(x,z,length,width,y0,depth):
 a=(length-width)/2
 return box(x-a,y0,z-width/2,2*a,depth,width).union(cylinder(x-a,y0,z,width/2,depth,(0,1,0))).union(cylinder(x+a,y0,z,width/2,depth,(0,1,0)))
def hex_y(x,y,z,af,depth):
 return cq.Workplane('XZ').center(x,z).polygon(6,af/math.cos(math.pi/6)).extrude(depth).translate((0,y,0))
def clamp_features(body,bore,height,screw_x=8.,ylo=-10.,yhi=10.,screw_z=4.,slit_start_z=-1.,slit_height=None):
 body=body.cut(cylinder(0,0,slit_start_z,bore/2,height+2))
 body=body.cut(box(0,-.6,slit_start_z,20,1.2,slit_height or height+2))
 body=body.cut(cylinder(screw_x,ylo-1,screw_z,1.7,yhi-ylo+2,(0,1,0)))
 # Hex recess at one end; 2.8 mm pocket, AF 5.7 mm.
 body=body.cut(hex_y(screw_x,ylo+2.8,screw_z,5.7,2.8))
 return body

models={};info={}
def add(name,shape,title,status,qty,notes):
 shape=shape.clean();solids=shape.solids().vals()
 assert len(solids)==1,(name,'must be one printable solid',len(solids))
 assert shape.val().isValid(),(name,'invalid geometry')
 assert shape.val().Volume()>0
 models[name]=shape;info[name]={'name_ru':title,'status':status,'quantity':qty,'notes':notes}

# Plate: horizontal in front view (X/Z); thickness along Y.
plate=box(0,0,0,P['plate_width'],P['plate_thickness'],P['plate_height']).edges('|Y').fillet(P['plate_corner_radius'])
for z in P['plate_slot_z']:plate=plate.cut(slot_y(P['plate_slot_x'],z,P['plate_slot_length'],P['plate_slot_width'],-1,P['plate_thickness']+2))
add('01_adapter_plate',plate,'Переходная пластина','agreed_prototype',1,'90×65×6; R4; два паза 20×3,5. Отверстий родной каретки пока нет.')

guide=box(0,20,0,24,4,60).union(box(0,0,0,24,20,8)).union(box(0,0,52,24,20,8))
guide=guide.cut(cylinder(12,10,-1,P['guide_bore']/2,62))
for z in P['guide_mount_z']:guide=guide.cut(cylinder(12,19,z,P['m3_clearance']/2,6,(0,1,0)))
add('02_rod_guide',guide,'Направляющая штока','agreed_prototype',1,'24×24×60; выступы 20×24×8; отверстие Ø6,4 пробное; крепёж Ø3,4 на высотах 15 и 45.')

# U frame with adjustable back mounting: generic placeholder, not a named servo fit.
sw=P['servo_ASSUMED_body_width']+2*P['servo_clearance_per_side'];sd=P['servo_ASSUMED_body_depth']+2*P['servo_clearance_per_side']
outerw=sw+8;depth=sd+4;sh=P['servo_ASSUMED_body_height']
holder=box(0,0,0,outerw,depth,5).union(box(0,sd,5,outerw,4,sh+6)).union(box(0,0,5,4,sd,sh)).union(box(outerw-4,0,5,4,sd,sh))
# Two holes on side rims for a hypothetical flange plane.
for x in [(outerw-P['servo_ASSUMED_mount_pitch'])/2,(outerw+P['servo_ASSUMED_mount_pitch'])/2]:
 holder=holder.cut(cylinder(x,sd/2,-1,P['servo_ASSUMED_mount_hole']/2,sh+8))
for x in [6,outerw-6]:holder=holder.cut(cylinder(x,sd-1,sh+8,1.7,6,(0,1,0)))
add('03_servo_holder_PROVISIONAL',holder,'Держатель серво — макет','measure_before_print',1,'Предположен корпус 24×13×24 мм, шаг ушек 28 мм. Не заявлена совместимость с SG90/MG90S; измерить выбранный серво.')

pad=box(-12.5,-10,0,25,20,8).edges('|Z').fillet(1)
pad=clamp_features(pad,P['clamp_bore'],8)
add('04_press_pad',pad,'Нажимная площадка','fit_test_required',1,'25×20×8; отверстие Ø6,2; разрезной зажим, винт М3 с гайкой. Площадка контакта с качалкой.')

collar=cylinder(0,0,0,10,8).union(box(6,-8,0,9,6,8)).union(box(6,2,0,9,6,8))
collar=clamp_features(collar,P['clamp_bore'],8,screw_x=11,ylo=-8,yhi=8)
add('05_rod_collar',collar,'Упор штока','fit_test_required',1,'Основное кольцо Ø20×8; добавлены ушки под М3, поэтому габарит по X 25 мм. Посадка Ø6,2 требует подбора.')

tip=cylinder(0,0,0,6,15).union(box(3,-6,5,8,12,8))
tip=tip.cut(cylinder(0,0,5,P['clamp_bore']/2,11)).cut(box(0,-.6,5,12,1.2,11))
tip=tip.cut(cylinder(8,-7,9,1.7,14,(0,1,0))).cut(hex_y(8,-3.2,9,5.7,2.8))
tip=tip.cut(cylinder(0,0,-1,4,2.2))
add('06_finger_tip',tip,'Наконечник пальца','fit_test_required',1,'Ø12×15 с боковым зажимом М3; отверстие под шток глухое 10 мм; снизу карман Ø8 глубиной 1,2 под мягкую накладку, которую не печатать из жёсткого пластика.')

bracket=box(0,0,0,32,27,6).union(box(0,22,6,32,5,28))
for x in [3,25]:
 rib=cq.Workplane('YZ').polyline([(3,6),(22,6),(22,29)]).close().extrude(4).translate((x,0,0))
 bracket=bracket.union(rib)
for x in [8,24]:
 bracket=bracket.cut(cylinder(x,9,-1,2.25,8)).cut(cylinder(x,21,23,2.25,7,(0,1,0)))
add('07_portal_bracket_PROVISIONAL',bracket,'Кронштейн портала — макет','measure_before_print',4,'32×27×34; основание6, стенка5, рёбра4. Отверстия Ø4,5 и их расположение условные; не размеры профиля Ender.')

stop=box(0,0,0,30,25,4).union(box(0,21,4,30,4,10))
for x in [8,22]:stop=stop.cut(cylinder(x,9,-1,1.7,6))
add('08_keyboard_stop',stop,'Упор клавиатуры','fit_test_required',2,'30×25; стенка высотой10 над основанием. Добавить мягкую накладку; высоту сверить с клавиатурой.')

clamp=box(0,0,0,40,25,5).union(box(0,21,5,40,4,8))
# Long slot in base, away from upright.
clamp=clamp.cut(cq.Workplane('XY').center(20,10).slot2D(24,3.5).extrude(7).translate((0,0,-1)))
add('09_keyboard_clamp',clamp,'Регулируемый прижим клавиатуры','fit_test_required',2,'40×25; паз24×3,5. Положение выбирается на основании; не должен перекрывать клавиши.')

mount=box(0,0,0,30,20,4).union(box(0,16,4,30,4,16))
mount=mount.cut(cq.Workplane('XY').center(15,7).slot2D(18,3.5).extrude(6).translate((0,0,-1)))
for x in [10,10+P['switch_ASSUMED_hole_pitch']]:mount=mount.cut(cylinder(x,15,12,1.2,6,(0,1,0)))
add('10_switch_mount_PROVISIONAL',mount,'Держатель концевика — макет','measure_before_print',1,'Предположен шаг креплений9,5 и Ø2,4. Подогнать под реальный концевик и место на раме.')

flag=box(0,0,0,25,15,4).union(box(0,11,4,25,4,12))
flag=flag.cut(cq.Workplane('XY').center(12.5,5).slot2D(16,3.5).extrude(6).translate((0,0,-1)))
add('11_switch_flag_PROVISIONAL',flag,'Ответный выступ концевика','measure_before_print',1,'Регулируемый выступ; высоту и точку контакта подобрать на раме.')

clip=box(0,0,0,25,15,4)
clip=clip.cut(cylinder(5,7.5,-1,1.7,6))
for x in [12,20]:clip=clip.cut(box(x-1,3,-1,2,9,6))
add('12_cable_clip',clip,'Кабельная скоба','fit_test_required',4,'25×15×4; два окна2×9 под стяжку; крепёжØ3,4.')

sensor=box(0,0,0,25,18,4).union(box(0,14,4,25,4,18))
sensor=sensor.cut(cq.Workplane('XY').center(12.5,6).slot2D(15,3.5).extrude(6).translate((0,0,-1)))
for x in [7.75,17.25]:sensor=sensor.cut(cylinder(x,13,14,1.2,6,(0,1,0)))
add('13_finger_up_sensor_PROVISIONAL',sensor,'Крепление датчика подъёма — макет','measure_before_print',1,'Условный механический микровыключатель, шаг9,5. Датчик и его положение ещё не выбраны.')

# Fit coupon: guide bores and hardware holes.
coupon=box(0,0,0,60,18,8)
for x,d in [(9,6.2),(23,6.4),(37,6.6),(51,3.4)]:coupon=coupon.cut(cylinder(x,9,-1,d/2,10))
add('00_fit_coupon',coupon,'Образец посадок','print_first',1,'Слева направо Ø6,2 / 6,4 / 6,6 / 3,4. Проверить шток и винт перед остальными деталями.')

checks=[]
for name,shape in models.items():
 exporters.export(shape,str(ROOT/'STEP'/f'{name}.step'))
 exporters.export(shape,str(ROOT/'STL'/f'{name}.stl'),tolerance=.05,angularTolerance=.12)
 imported=importers.importStep(str(ROOT/'STEP'/f'{name}.step'))
 assert len(imported.solids().vals())==1
 assert imported.val().isValid()
 v0=shape.val().Volume();v1=imported.val().Volume();assert abs(v0-v1)<max(.001,v0*1e-6),(name,v0,v1)
 bb=shape.val().BoundingBox();info[name]['bounding_box_mm']=[round(bb.xlen,3),round(bb.ylen,3),round(bb.zlen,3)]
 checks.append({'file':name,'valid_solid':True,'step_roundtrip_volume_mm3':round(v1,3),'solid_count':1})

# Verify two known parts really fit the established slot scheme.
fitted_guide=guide.translate((33,-24,2.5))
assert plate.val().intersect(fitted_guide.val()).Volume()<1e-5
for gz,pz in zip(P['guide_mount_z'],P['plate_slot_z']):assert abs(gz+2.5-pz)<1e-8
known=cq.Assembly(name='Plate_and_guide_FIT_REFERENCE')
known.add(plate,name='adapter_plate',color=cq.Color(.2,.5,.7))
known.add(fitted_guide,name='rod_guide',color=cq.Color(.2,.65,.55))
known.save(str(ROOT/'STEP'/'A_plate_and_guide_FIT_REFERENCE.step'))

# Display layout: separate parts, deliberately not a completed assembly.
layout=cq.Assembly(name='ALL_PARTS_DISPLAY_LAYOUT_NOT_ASSEMBLY')
for idx,(name,shape) in enumerate(models.items()):
 bb=shape.val().BoundingBox();loc=cq.Location(cq.Vector((idx%4)*120-bb.xmin,(idx//4)*110-bb.ymin,-bb.zmin))
 layout.add(shape,name=name,loc=loc,color=cq.Color(.24,.64,.59) if 'PROVISIONAL' not in name else cq.Color(.85,.61,.32))
layout.save(str(ROOT/'STEP'/'B_all_parts_DISPLAY_LAYOUT.step'))

(ROOT/'source'/'parts_manifest.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
(ROOT/'source'/'geometry_checks.json').write_text(json.dumps(checks,indent=2))
with (ROOT/'parts_list.csv').open('w',encoding='utf-8-sig',newline='') as f:
 wr=csv.writer(f,delimiter=';');wr.writerow(['Файл','Название','Статус','Количество','Габариты XYZ мм','Примечание'])
 for name,item in info.items():wr.writerow([name,item['name_ru'],item['status'],item['quantity'],item['bounding_box_mm'],item['notes']])

# Actual geometry render, not an invented illustration.
fig=plt.figure(figsize=(16,14),facecolor='white')
for idx,(name,shape) in enumerate(models.items()):
 ax=fig.add_subplot(4,4,idx+1,projection='3d')
 verts,faces=shape.val().tessellate(.3,.25)
 points=[(v.x,v.y,v.z) for v in verts]
 polys=[[points[k] for k in face] for face in faces]
 col='#daae73' if 'PROVISIONAL' in name else '#70b7b0'
 import numpy as np
 from matplotlib.colors import to_rgb
 arr=np.array(polys);norm=np.cross(arr[:,1]-arr[:,0],arr[:,2]-arr[:,0]);norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-12)
 light=np.array([-.3,-.6,.75]);light/=np.linalg.norm(light)
 shades=.58+.42*np.maximum(norm@light,0);colors=np.clip(np.array(to_rgb(col))[None,:]*shades[:,None],0,1)
 ax.add_collection3d(Poly3DCollection(polys,facecolors=colors,edgecolors='none',linewidths=0,alpha=1))
 bb=shape.val().BoundingBox();mid=((bb.xmin+bb.xmax)/2,(bb.ymin+bb.ymax)/2,(bb.zmin+bb.zmax)/2);r=max(bb.xlen,bb.ylen,bb.zlen)/2*1.13
 ax.set_xlim(mid[0]-r,mid[0]+r);ax.set_ylim(mid[1]-r,mid[1]+r);ax.set_zlim(mid[2]-r,mid[2]+r);ax.set_box_aspect((1,1,1));ax.view_init(24,-65);ax.set_axis_off()
 ax.set_title(name.replace('_PROVISIONAL','*'),fontsize=9,pad=-2)
fig.suptitle('МОДЕЛИ ДЛЯ SOLIDWORKS / * размеры крепления предварительные',fontsize=18,color='#20394d')
fig.tight_layout(rect=[0,0,1,.95]);fig.savefig(ROOT/'preview'/'parts_catalog.png',dpi=130);plt.close(fig)

README='''КОМПЛЕКТ ПЕЧАТНЫХ ДЕТАЛЕЙ — v1, 06.10.2026

ОТКРЫТИЕ В SOLIDWORKS
Распакуйте архив. Файл → Открыть → выберите .step из STEP.
STEP содержит точное твердотельное представление, а не полигональную сетку.
После импорта можно сохранить деталь как .SLDPRT. Однако дерево исходных эскизов
и операций SolidWorks этим не создаётся: это импортированное тело.
В этой среде нет установленного SolidWorks, поэтому готовые нативные .SLDPRT/.SLDASM
не создавались. STEP проверены обратным импортом в CAD-ядро; открытие именно
в вашей версии SolidWorks ещё не проверено.
STL — для слайсера, единицы при импорте выбрать миллиметры.

ЧТО В КОМПЛЕКТЕ
14 отдельных печатных моделей (13 деталей + пробный образец посадок).
Каждая есть в STEP и STL. parts_list.csv — русские названия, размеры и примечания.
preview/parts_catalog.png — изображения именно экспортированной геометрии.
A_plate_and_guide_FIT_REFERENCE.step — только проверенное размещение пластины
и направляющей: нижний край направляющей на 2,5 мм выше низа пластины.
B_all_parts_DISPLAY_LAYOUT.step — все детали разложены отдельно для просмотра;
это не рабочая сборка и не указание положения деталей при монтаже.

СОГЛАСОВАННЫЕ РАЗМЕРЫ
Пластина 90×65×6, R4; пазы20×3,5, центры X45, Z17,5/47,5.
Направляющая24×24×60; задняя планка4; выступы20×24×8;
отверстия штокаØ6,4; крепёжØ3,4, X12, Z15/45.
Крепёж направляющей совпадает с пазами пластины, пересечений тел нет.
Крепления самой пластины к каретке Ender намеренно не добавлены: размеров нет.

ПЕРЕД ПЕЧАТЬЮ
Сначала 00_fit_coupon: отверстияØ6,2/6,4/6,6/3,4 слева направо.
Подберите свободную посадку направляющей и зажимную посадку остальных деталей.
Мягкий наконечник, пружина, металлический шток, серво, винты и гайки покупаются.
Площадки/упоры/наконечник получили зажимы М3 и карманы под гайку, что немного
изменило их внешнюю форму относительно концептуальных картинок.
Проверьте гайку, прочность ушек, усилие зажима и доступ к винтам на стенде.

НЕ ПЕЧАТАТЬ БЕЗ УТОЧНЕНИЯ
Все файлы с PROVISIONAL — размерные макеты. Они не привязаны к реальному
серво, профилю Ender или выбранному концевику. Включены, чтобы комплект
содержал все обсуждавшиеся детали, а не только первые две.
Держатель серво: условный корпус24×13×24, шаг ушек28, отверстияØ2,4;
это не заявленная совместимость с MG90S/SG90. По выбранному серво нужно
скорректировать его посадку, положение вала, ориентацию и крепления.
Кронштейн портала: условные М4 и расстояния; реальные профили/стойки измерить.
Кронштейны датчиков: условный шаг9,5; выбранные датчики пока неизвестны.
Упоры клавиатуры и скобы также сверить с реальной установкой.
Полная механическая совместимость и работоспособность всего узла пока не испытаны.

ИСХОДНИКИ
source/build_cad_parts.py + parameters.json — параметрический генератор CadQuery2.7.
Изменение parameters.json меняет только параметры, реально используемые скриптом;
остальные формы и размеры редактируются в исходнике или в SolidWorks.
Для повторной генерации нужны Python + cadquery + matplotlib.
Печатные детали не являются рассчитанными силовыми креплениями для любых нагрузок.
Выбирайте ориентацию, материал и усиление после проверки на стенде.

Справка STEP-импорта: https://help.solidworks.com/2025/english/SolidWorks/sldworks/t_reading_step_iges_acis_sw.htm
'''
(ROOT/'README_RU.txt').write_text(README,encoding='utf-8')
if Path(__file__).resolve()!=(ROOT/'source'/'build_cad_parts.py').resolve():shutil.copy2(__file__,ROOT/'source'/'build_cad_parts.py')
archive=ROOT.parent/'solidworks_printed_parts_v1.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for f in sorted(ROOT.rglob('*')):
  if f.is_file():z.write(f,arcname=str(Path(ROOT.name)/f.relative_to(ROOT)))
print('Generated',len(models),'single solid models; all STEP roundtrips valid.')
print('Plate/guide fit: no intersections, hole centres match.')
print(archive,archive.stat().st_size)
