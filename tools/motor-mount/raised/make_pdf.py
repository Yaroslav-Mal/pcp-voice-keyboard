from pathlib import Path
import json, math
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4,landscape
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, Color, white
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'models'/'motor-mount'/'raised-v1';WORK=OUT/'_build'
P=json.loads((OUT/'parameters.json').read_text()); G=json.loads((WORK/'drawing_geometry.json').read_text())
pdfmetrics.registerFont(TTFont('Arial','C:/Windows/Fonts/arial.ttf'))
pdfmetrics.registerFont(TTFont('ArialBold','C:/Windows/Fonts/arialbd.ttf'))
W,H=landscape(A4)
c=canvas.Canvas(str(OUT/'mount_drawing_RU.pdf'),pagesize=(W,H))
c.setTitle('Creality 42-34 - примерочная модель крепления')
c.setAuthor('Engineering layout from supplied photographs')
navy=HexColor('#173d4a'); teal=HexColor('#327789'); gray=HexColor('#5b6973');amber=HexColor('#975a16')
def text(x,y,s,size=10,color=navy,bold=False):
    c.setFillColor(color);c.setFont('ArialBold' if bold else 'Arial',size);c.drawString(x*mm,y*mm,s)
def line(x1,y1,x2,y2,color=gray,width=.5):
    c.setStrokeColor(color);c.setLineWidth(width);c.line(x1*mm,y1*mm,x2*mm,y2*mm)
def para(x,y,s,width,size=9,leading=4.8,color=navy):
    words=s.split(); row=''
    for word in words:
        nextrow=(row+' '+word).strip()
        if pdfmetrics.stringWidth(nextrow,'Arial',size)>width*mm:
            text(x,y,row,size,color);y-=leading;row=word
        else: row=nextrow
    if row:text(x,y,row,size,color)
    return y-leading
def footer(n):
    line(14,12,283,12,color=HexColor('#d9e0e5'))
    text(14,7,'19.10.2026  |  Все размеры в мм  |  Прототип для проверки компоновки',8,gray)
    text(273,7,f'{n} / 2',8,gray)
def header(title,subtitle):
    text(14,194,title,20,bold=True);text(14,184,subtitle,10,gray)

header('Крепление двигателя Creality 42-34','Комплект STEP + STL  •  Вал перпендикулярно площадке, вниз  •  Зазор корпуса от синей линии: 10 мм')
c.drawImage(str(OUT/'preview.png'),11*mm,59*mm,width=168*mm,height=120*mm,mask='auto')
text(183,168,'Что заложено в модель',13,bold=True)
rows=[('Корпус мотора','42,3 × 42,3 × 34'),('Мотор: шаг отверстий','31 × 31'),('Мотор: отверстия / выступ','4 × Ø3,4 / Ø22,6'),('Верхняя площадка','52 × 62 × 6'),('Кронштейн в сборе','82,15 × 92 × 32'),('Положение оси от линии','x = 31,15; y = 0'),('Точки крепления к металлу','3 штатных болта, оценка'),('Дополнительные проставки','2 шт. по 5 мм, опция')]
yy=158
for name,val in rows:
    text(183,yy,name,8.7,gray);text(183,yy-5,val,10,bold=True);yy-=13
c.setFillColor(HexColor('#fff2df'));c.roundRect(14*mm,22*mm,269*mm,34*mm,3*mm,stroke=0,fill=1)
text(19,46,'Высота и траектория ремня пока не подтверждены',11,amber,True)
para(19,39,'Высота нижнего торца мотора H = 32 мм назначена для предварительной модели, а не измерена по фото. При принятом вале 20 мм его конец находится на 12 мм выше металла. Шкив в этом варианте выше площадки; видимые направляющие колёса находятся ниже неё. Привод в такой компоновке ещё не согласован.',257,9,4.8,amber)
footer(1);c.showPage()

header('Размеры и примерка','Контуры основания и верхней площадки ниже выполнены 1:1. Печать PDF: 100%, без подгонки к листу.')
def shape(key,ox,oy,fill):
    c.setFillColor(fill)
    for tri in G[key]['triangles']:
        p=c.beginPath();p.moveTo((ox+tri[0][0])*mm,(oy+tri[0][1])*mm)
        for a,b in tri[1:]:p.lineTo((ox+a)*mm,(oy+b)*mm)
        p.close();c.drawPath(p,stroke=0,fill=1)
    for a,b in G[key]['edges']:line(ox+a[0],oy+a[1],ox+b[0],oy+b[1],navy,.45)
def dimh(a,b,y,label):
    line(a,y,b,y);line(a,y-1.8,a,y+1.8);line(b,y-1.8,b,y+1.8)
    text((a+b)/2-8,y+1.6,label,8)
def dimv(x,a,b,label):
    line(x,a,x,b);line(x-1.8,a,x+1.8,a);line(x-1.8,b,x+1.8,b)
    c.saveState();c.translate((x-1.8)*mm,((a+b)/2-7)*mm);c.rotate(90);c.setFont('Arial',8);c.setFillColor(navy);c.drawString(0,0,label);c.restoreState()
ox,oy=42,116
shape('base',ox,oy,HexColor('#d4e8ee'))
text(17,174,'Основание / шаблон посадки',11,bold=True)
dimh(ox-25,ox+57.15,oy-52,'82,15')
dimv(ox-29,oy-46,oy+46,'92')
c.setDash(3,2);line(ox,oy-46,ox,oy+46,HexColor('#178acf'),1);c.setDash()
text(ox+1,oy+43,'x = 0',7,HexColor('#178acf'))
for x,y in P['base_anchors']:
    line(ox+x-3,oy+y,ox+x+3,oy+y,gray,.35);line(ox+x,oy+y-3,ox+x,oy+y+3,gray,.35)
# Datum ambiguity is drawn explicitly rather than silently assigning the existing opening.
c.setStrokeColor(amber);c.setLineWidth(.7);c.circle((ox+7)*mm,oy*mm,4*mm,stroke=1,fill=0)
text(ox-18,oy-8,'Паз по фото ≈ x 7',7.5,amber)
c.setStrokeColor(teal);c.circle((ox+31.15)*mm,oy*mm,2.5*mm,stroke=1,fill=0)
text(ox+18,oy+6,'Вал x 31,15',7.5,teal)
line(ox+10,oy-21.15,ox+52.3,oy-21.15,gray,.5)
line(ox+10,oy-21.15,ox+10,oy+21.15,gray,.5)
line(ox+10,oy+21.15,ox+52.3,oy+21.15,gray,.5)
line(ox+52.3,oy-21.15,ox+52.3,oy+21.15,gray,.5)
dimh(ox,ox+10,oy-25,'10')

tx,ty=126,119
shape('plate',tx,ty,HexColor('#d8f0ec'))
text(131,174,'Площадка мотора',11,bold=True)
dimh(tx+5.15,tx+57.15,ty-37,'52')
dimv(tx+62,ty-31,ty+31,'62')
dimh(tx+15.65,tx+46.65,ty-21,'31')
text(133,77,'Толщина 6; центр Ø22,6',9)
text(133,71,'4 × Ø3,4 на квадрате 31 × 31',9)
text(133,65,'4 × Ø4,5 для крепления к стойкам',8.5)

text(214,174,'Высота / вид сбоку',11,bold=True)
sx,sz=217,97
line(sx,sz,sx+64,sz,gray,1)
c.setFillColor(HexColor('#327789'));c.rect((sx+3)*mm,sz*mm,52*mm,6*mm,fill=1,stroke=0)
for x in [20,46]:c.rect((sx+x-6)*mm,(sz+6)*mm,12*mm,20*mm,fill=1,stroke=0)
c.setFillColor(HexColor('#60c4c4'));c.rect((sx+3)*mm,(sz+26)*mm,52*mm,6*mm,fill=1,stroke=0)
c.setFillColor(HexColor('#e8ecef'));c.setStrokeColor(gray);c.rect((sx+7.85)*mm,(sz+32)*mm,42.3*mm,34*mm,fill=1,stroke=1)
line(sx+29,sz+12,sx+29,sz+32,amber,2)
dimv(sx-2,sz,sz+32,'H = 32*')
text(215,86,'* Предварительно; не размер с фото.',8,amber)
para(215,79,'Подъём на 5 мм: установить обе проставки под верхнюю площадку и подобрать длину винтов.',65,8.5,4.7)

line(14,57,283,57,HexColor('#d9e0e5'))
text(14,50,'Перед полной печатью',10,bold=True)
para(14,44,'Сначала примерить тонкий шаблон 04. Точки болтов: (-15; +36), (-15; -36), (+45; 0), оценка по фото ±3 мм. Пазы 10,4 × 16,4 рассчитаны на подгонку; окончательные размеры снять с механизма.',90,8.5,4.5)
text(111,50,'Два условия пока не совпадают',10,amber,True)
para(111,44,'При зазоре корпуса 10 мм ось получается x = 31,15. Центр старого паза по фото около x = 7. Поэтому совпадение с этим пазом не заложено: нужен точный замер или изменение положения мотора.',85,8.5,4.5,amber)
text(203,50,'Сборка и крепёж',10,bold=True)
para(203,44,'M3 для мотора; M4 для площадки. На болтах роликов нужны металлические ограничители сжатия пластика и сохранение исходных проставок. Длины и резьбу проверить. Подробности: README_RU.md.',80,8.5,4.5)
footer(2);c.save()
print(OUT/'mount_drawing_RU.pdf')
