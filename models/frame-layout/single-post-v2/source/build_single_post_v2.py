from pathlib import Path
import cadquery as cq
from cadquery import exporters,importers
import json,zipfile,shutil,math
ROOT=Path(__file__).resolve().parent
OUT=(ROOT.parent if ROOT.name=='source' else ROOT/'outputs'/'single_post_v2')
for d in ['STEP','STL','source']:(OUT/d).mkdir(parents=True,exist_ok=True)
models={};meta={}
def box(x,y,z,w,d,h):return cq.Workplane('XY').box(w,d,h,centered=False).translate((x,y,z))
def cyl(x,y,z,r,h,axis=(0,0,1)):return cq.Workplane(obj=cq.Solid.makeCylinder(r,h,cq.Vector(x,y,z),cq.Vector(*axis)))
def add(n,s,ru,q,note):
 s=s.clean();assert len(s.solids().vals())==1,n;assert s.val().isValid(),n
 models[n]=s;meta[n]={'название':ru,'количество':q,'примечание':note}
def yh(s,x,z,y=-1,depth=8,d=3.4):return s.cut(cyl(x,y,z,d/2,depth,(0,1,0)))
# Z module fixed backplate. X horizontal, Y depth, Z up, mm.
b=box(-40,0,0,80,6,150).edges('|Y').fillet(3)
for z in [5,115]:
 for x in [-32,32]:b=yh(b,x,z)
for x in [-22,22]:
 for z in [132,142]:b=yh(b,x,z)
add('01_Z_backplate_CARRIAGE_FIT_REQUIRED',b,'Основание вертикального модуля Z',1,'80×150×6. Отверстия наших узлов заданы; отверстия к каретке Ender не добавлены — нужны измерения.')
# Same crossbar at top/bottom, rod sockets and radial lock screws.
e=box(-36,-38,0,72,38,10)
for x in [-25,25]:
 e=e.cut(cyl(x,-18,-1,3.1,12))
 # M3 through sidewall into rod socket; plastic pilot for tapping, no false metal thread.
 e=e.cut(cyl(x,-39,5,1.25,20,(0,1,0)))
e=e.cut(cyl(0,-22,-1,4.8,12))
for x in [-32,32]:e=yh(e,x,5,y=-39,depth=40)
add('02_Z_rod_support',e,'Опора двух направляющих',2,'Два отверстияØ6,2, межосевое50; центральный проходØ9,6. РадиальныеØ2,5 под последующее нарезание М3/подбор фиксации. Длинные крепёжные винты через глубину38 и пластину6.')
# NEMA17 shelf; nut-interface still measured separately.
m=box(-28,-46,140,56,46,6).union(box(-28,-6,126,56,6,20))
for x in [-15.5,15.5]:
 for y in [-37.5,-6.5]:m=m.cut(cyl(x,y,139,1.7,8))
m=m.cut(cyl(0,-22,139,11.2,8))
for x in [-22,22]:
 for z in [132,142]:m=yh(m,x,z,y=-7,depth=8)
# Shelf reinforces with small ribs outside central coupler.
for x in [-28,24]:m=m.union(cq.Workplane('YZ').polyline([(-15,140),(0,140),(0,128)]).close().extrude(4).translate((x,0,0)))
# Export part local to make small-coordinate editable file.
m=m.translate((0,0,-126))
add('03_Z_motor_bracket_NEMA17_CHECK',m,'Кронштейн мотора Z',1,'Моторный квадрат31×31, отверстияØ3,4, центрØ22,4. Проверить именно свой мотор, длину винтов, муфту и доступ к крепежу.')
# Moving slider with two rod bores; flange nut interface assumed and flagged.
s=box(-36,-38,40,72,34,20)
for x in [-25,25]:s=s.cut(cyl(x,-18,39,3.2,22))
s=s.cut(cyl(0,-22,39,5.3,22))
for ang in [0,90,180,270]:
 a=math.radians(ang);s=s.cut(cyl(8*math.cos(a),-22+8*math.sin(a),39,1.7,22))
# Separate finger-holder attachment to forward face (two M3).
for x in [-8,8]:s=yh(s,x,44,y=-39,depth=9,d=2.5)
s=s.translate((0,0,-40))
add('04_Z_slider_NUT_FIT_REQUIRED',s,'Ползун с креплением гайки винта',1,'РодыØ6, пробные отверстияØ6,4. Гайка условная: корпусØ10, фланец≤22, 4 крепления на окружностиØ16. Реальную гайку измерить; резьба винта в пластике не моделируется. Передние глухие отверстияØ2,5 глубиной8 под нарезаниеМ3 для детали05; подобрать длину винтов.')
# Printed guide for compliant finger attaches in front of slider.
f=box(-12,-16,0,24,16,18)
f=f.cut(cyl(0,-9,-1,3.2,20))
for x in [-8,8]:f=yh(f,x,14,y=-17,depth=18)
add('05_finger_spring_guide',f,'Направляющая подпружиненного пальца',1,'24×16×18; отверстиеØ6,4. Крепится к передней грани ползуна. Шток6, верхний стопор и нижняя пружина — отдельные элементы.')
# Shaft collars with simple clamp slit and transverse screw, nut recess.
def hex_y(x,y,z,af,depth):return cq.Workplane('XZ').center(x,z).polygon(6,af/math.cos(math.pi/6)).extrude(depth).translate((0,y,0))
c=cyl(0,0,0,7,6).union(box(4,-6,0,8,12,6))
c=c.cut(cyl(0,0,-1,3.1,8)).cut(box(0,-.5,-1,14,1,8))
c=c.cut(cyl(9,-7,3,1.7,14,(0,1,0))).cut(hex_y(9,-3.5,3,5.6,2.5))
add('06_finger_stop_collar',c,'Верхний стопор штока',1,'ЗажимØ6,2 с винтомМ3; опирается сверху на направляющую и не даёт пальцу выпасть вниз.')
t=cyl(0,0,0,6,15).union(box(3,-6,5,9,12,8))
t=t.cut(cyl(0,0,5,3.1,11)).cut(box(0,-.5,5,14,1,11))
t=t.cut(cyl(9,-7,9,1.7,14,(0,1,0))).cut(hex_y(9,-3.5,9,5.6,2.5)).cut(cyl(0,0,-1,4,2.2))
add('07_soft_tip_holder',t,'Держатель мягкого наконечника',1,'Глухая посадка штока6; снизу карманØ8 глубиной1,2 под резину/силикон. Пружина опирается на верхнюю часть держателя.')
# keyboard accessories standalone, for fastening to a rigid sheet.
k=box(0,0,0,30,25,4).union(box(0,21,4,30,4,10))
for x in [8,22]:k=k.cut(cyl(x,9,-1,1.7,6))
add('08_keyboard_stop',k,'Упор клавиатуры',2,'Крепится на подвижное ложе. Высоту сверить с корпусом клавиатуры.')
k=box(0,0,0,40,25,5).union(box(0,21,5,40,4,8))
k=k.cut(cq.Workplane('XY').center(20,10).slot2D(24,3.5).extrude(7).translate((0,0,-1)))
add('09_keyboard_clamp',k,'Прижим клавиатуры',2,'Паз24×3,5 для регулировки. Добавить мягкую накладку.')
l=box(0,0,0,30,20,4).union(box(0,16,4,30,4,16))
l=l.cut(cq.Workplane('XY').center(15,7).slot2D(18,3.5).extrude(6).translate((0,0,-1)))
for x in [10,19.5]:l=yh(l,x,12,y=15,depth=6,d=2.4)
add('10_Z_limit_mount_SENSOR_FIT_REQUIRED',l,'Крепление концевика Z',1,'Шаг отверстий датчика9,5 условный. Место на основании Z сверлить/моделировать после выбора концевика.')
flag=box(0,0,0,25,15,4).union(box(0,11,4,25,4,12))
flag=flag.cut(cq.Workplane('XY').center(12.5,5).slot2D(16,3.5).extrude(6).translate((0,0,-1)))
add('11_Z_limit_flag',flag,'Ответный выступ концевика',1,'Крепится на ползун, положение подбирается. Не показан в сборке, пока не выбран датчик.')
cable=box(0,0,0,25,15,4).cut(cyl(5,7.5,-1,1.7,6))
for x in [12,20]:cable=cable.cut(box(x-1,3,-1,2,9,6))
add('12_cable_clip',cable,'Кабельная скоба',4,'Для проводов движущегося Z-модуля и USB клавиатуры. Оставить петлю на весь ход.')
# Frame alignment wedges: optional printed blocks, not structural substitute.
g=box(0,0,0,40,40,6).union(box(0,34,6,40,6,34))
for x in [3,33]:g=g.union(cq.Workplane('YZ').polyline([(4,6),(34,6),(34,36)]).close().extrude(4).translate((x,0,0)))
for x in [12,28]:g=g.cut(cyl(x,14,-1,2.75,8));g=yh(g,x,25,y=33,depth=8,d=5.5)
add('13_alignment_corner_FRAME_FIT_REQUIRED',g,'Установочный уголок рамы — макет',2,'Не рассчитан как единственная силовая опора консоли. УсловныеМ5, шаг16. Основное соединение стойки и балки — металлическое; размеры профилей и крепежа ещё нужны.')
q=box(0,0,0,75,18,8)
for x,d in [(9,6.1),(23,6.2),(37,6.4),(51,6.6),(65,3.4)]:q=q.cut(cyl(x,9,-1,d/2,10))
add('00_fit_coupon',q,'Образец посадок',1,'Слева направо6,1/6,2/6,4/6,6/3,4. Печатать первым.')
checks=[]
for n,s in models.items():
 exporters.export(s,str(OUT/'STEP'/f'{n}.step'));exporters.export(s,str(OUT/'STL'/f'{n}.stl'),tolerance=.05,angularTolerance=.1)
 r=importers.importStep(str(OUT/'STEP'/f'{n}.step'));assert len(r.solids().vals())==1 and r.val().isValid()
 assert abs(r.val().Volume()-s.val().Volume())<.01
 checks.append({'file':n,'valid':True,'solids':1,'volume_mm3':round(s.val().Volume(),2)})
# Concept Z assembly: internal interfaces checked; no invented motor, nut or rail mesh.
parts={
 'backplate':b,'bottom_support':e,'top_support':e.translate((0,0,110)),
 'motor_bracket':m.translate((0,0,126)),
 'slider':models['04_Z_slider_NUT_FIT_REQUIRED'].translate((0,0,40)),
 'finger_guide':f.translate((0,-38,30)),
 'finger_collar':c.translate((0,-47,48)),
 'tip_holder':t.translate((0,-47,0)),
}
# Check full 10mm command stroke with moving finger assembly at fixed relative extension.
fixed=['backplate','bottom_support','top_support','motor_bracket']
moving=['slider','finger_guide','finger_collar','tip_holder']
for dz in [-5,0,5]:
 for a in fixed:
  for bb in moving:
   v=parts[a].val().intersect(parts[bb].translate((0,0,dz)).val()).Volume()
   assert v<1e-4,(a,bb,dz,v)
# pairwise printed intersections at rest
names=list(parts)
for j,a in enumerate(names):
 for bb in names[j+1:]:
  v=parts[a].val().intersect(parts[bb].val()).Volume();assert v<1e-4,(a,bb,v)
asm=cq.Assembly(name='Z_module_CONCEPT_10mm_stroke')
for n,s in parts.items():asm.add(s,name=n,color=cq.Color(.2,.58,.65) if n in fixed else cq.Color(.88,.57,.24))
# Bought rods/finger only as reference bodies; do not export these to STL.
for x in [-25,25]:asm.add(cyl(x,-18,0,3,120),name='BOUGHT_guide_rod_'+str(x).replace('-','minus'),color=cq.Color(.7,.7,.72))
asm.add(cyl(0,-47,5,3,49),name='BOUGHT_finger_rod',color=cq.Color(.7,.7,.72))
asm.save(str(OUT/'STEP'/'A_Z_module_CONCEPT.step'))
(OUT/'source'/'geometry_checks.json').write_text(json.dumps(checks,indent=2))
(OUT/'parts_list_RU.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
readme='''КОМПЛЕКТ V2 — ОДНА СТОЙКА, ПОДВИЖНАЯ КЛАВИАТУРА, ВИНТОВАЯ Z
09.10.2026. Все размеры в мм.

Открывайте STEP в SolidWorks через Файл → Открыть. Можно сохранить как SLDPRT,
но исходного дерева операций SolidWorks не будет. STL предназначены для слайсера.
SolidWorks в этой среде не установлен; файлы проверены обратным STEP-импортом.

СХЕМА: фиксированная консольная балка X на одной стойке; платформа клавиатуры
движется по Y; отдельный короткий винтовой модуль Z на каретке X.
Прежние модели под серво и горизонтальный двухвинтовой портал для этого варианта
не применять автоматически.

14 моделей = 13 деталей/типов деталей + образец посадок. Количество экземпляров
каждой детали и русские пояснения — parts_list_RU.json. Файлы с FIT_REQUIRED или
CHECK необходимо уточнить по реальным компонентам перед печатью.

ПРИНЯТЫЙ ВАРИАНТ МОДУЛЯ Z
Вместо рельсовой направляющей на концептуальной картинке использованы два гладких
металлических стержня Ø6 с межосевым расстоянием50 мм и печатный ползун.
Это упрощает печатные детали, но свободный ход/люфт надо подобрать на образце.
Стойки и балка — металлические. Большое ложе клавиатуры — жёсткая листовая деталь,
на него печатаются только упоры и прижимы. Их общий размер зависит от клавиатуры.
Родная Y-каретка и ременной привод предполагаются сохранёнными.

МОТОР И ГАЙКА
Моторное крепление: NEMA17, отверстия на квадрате31, центральный проход22,4.
Источник примера: https://www.pololu.com/file/0J785/2266-dimension-diagram.pdf
Проверить фактический мотор Ender, центрирующий буртик, вал, длину винтов и муфту.
Посадка гайки УСЛОВНА: корпусØ10, фланец≤22, 4 отверстия на окружностиØ16.
Измерить гайку вашего винта. Не печатать 04 до проверки этих размеров.
Гайка, винт, муфта, мотор, пружина, металлические стержни и крепёж — покупные.
Муфта и мотор не показаны в STEP-сборке: конкретные модели не выбраны.
Центральный винт также не включён в сборку, чтобы не выдавать условный цилиндр
за готовый резьбовой узел. Его ось X0,Y-22. Мотор ставится сверху кронштейна.
Осевую фиксацию винта, длину муфты и посадку вала нужно согласовать на стенде.

ПАЛЕЦ
Шток6 скользит в детали05. Стопор06 установлен над ней и удерживает палец
от выпадения. Между низом05 и верхом07 ставится пружина сжатия с внутренним
диаметром больше6. При контакте с клавишей наконечник поднимается относительно
направляющей и сжимает эту пружину. Стопор06 отрывается от верхней поверхности05.
Нужны ограниченный ход и настройка усилия. Мягкая накладкаØ8 приклеивается снизу07.
Свойства/длина пружины ещё не выбраны, её CAD-модель намеренно отсутствует.

ПРОВЕРКИ
Все 14 отдельных моделей — по одному валидному телу; STEP повторно импортированы.
В A_Z_module_CONCEPT проверено отсутствие объёмных пересечений печатных деталей
при исходном положении и перемещении ползуна на ±5 мм (ход10 мм).
Это геометрическая проверка выбранных тел, не проверка нагрузок, крепёжных винтов,
подключения двигателя или работоспособности всего станка.

ЧТО ПОКА НЕ ОПРЕДЕЛЕНО
Отверстия основания Z к родной каретке; совместимость со всей длиной X;
крепление ложа к Y-каретке; силовое соединение стойки/балки; концевик и его место;
габариты корпуса и нужный ход. Для этих мест необходимы измерения донора.
Уголок13 — только установочный макет, а не рассчитанная несущая замена металлу.
Сам мотор на каретке увеличивает прогиб консоли — проверка жёсткости обязательна.

ПОРЯДОК
1. Образец00. 2. Измерить мотор/гайку/каретку. 3. Подогнать отмеченные модели.
4. Собрать Z отдельно и проверить скольжение/глубину на одной клавише.
5. Поставить Z на каретку и проверить консоль. 6. Изготовить ложе и упоры.
Не запускайте сразу печать всего набора.

source/build_single_post_v2.py — генератор геометрии (Python, CadQuery2.7).
'''
(OUT/'README_RU.txt').write_text(readme,encoding='utf-8')
if Path(__file__).resolve()!=(OUT/'source'/'build_single_post_v2.py').resolve():shutil.copy2(__file__,OUT/'source'/'build_single_post_v2.py')
archive=OUT.parent/'single_post_solidworks_v2.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(OUT.rglob('*')):
  if p.is_file():z.write(p,str(Path(OUT.name)/p.relative_to(OUT)))
print('Models:',len(models),'Valid STEP roundtrips:',len(checks))
print('Printed parts collision checks pass at -5, 0, +5 mm.')
print(archive)
