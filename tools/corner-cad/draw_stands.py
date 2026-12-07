from pathlib import Path
from math import atan2, cos, sin
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT=Path(__file__).resolve().parents[2]
W,H=landscape(A4)
for name,filename in [('A','arial.ttf'),('AB','arialbd.ttf')]:
    pdfmetrics.registerFont(TTFont(name,str(Path(r'C:\Windows\Fonts')/filename)))
c=canvas.Canvas(str(ROOT/'models/frame-supports/four-corners/drawings.pdf'),pagesize=(W,H))
c.setTitle('ПЦП • Эскизы четырёх стоек')
INK='#172e3a'; MUTED='#49616c'; FRAME='#637786'; METAL='#d8e1e6'
PLASTIC='#d9eeeb'; TEAL='#13746e'; SEAT='#addbd1'; AMBER='#9b4c22'
GAP='#fae5d2'; BLUE='#29677e'; RULE='#d7e2e4'; BG='#f8fbfb'; WHITE='#ffffff'

def txt(x,y,s,size=10,color=INK,bold=False,align='left'):
    c.setFillColor(HexColor(color))
    c.setFont('AB' if bold else 'A',size)
    getattr(c,{'left':'drawString','center':'drawCentredString','right':'drawRightString'}[align])(x,H-y,s)

def style(color,weight,dash,fill=None):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(weight)
    c.setDash(dash)
    if fill: c.setFillColor(HexColor(fill))

def line(x,y,a,b,color=INK,w=.8,dash=()):
    style(color,w,dash)
    c.line(x,H-y,a,H-b)

def rect(x,y,a,b,fill=None,color=INK,w=.8,dash=(),r=0):
    style(color,w,dash,fill)
    args=(min(x,a),H-max(y,b),abs(a-x),abs(b-y))
    if r: c.roundRect(*args,r,stroke=1,fill=bool(fill))
    else: c.rect(*args,stroke=1,fill=bool(fill))

def poly(pts,fill=None,color=INK,w=.8,dash=(),close=True):
    style(color,w,dash,fill)
    p=c.beginPath()
    p.moveTo(pts[0][0],H-pts[0][1])
    for x,y in pts[1:]: p.lineTo(x,H-y)
    if close: p.close()
    c.drawPath(p,stroke=1,fill=bool(fill))

def circle(x,y,r,fill=None,color=INK,w=.8,dash=()):
    style(color,w,dash,fill)
    c.circle(x,H-y,r,stroke=1,fill=bool(fill))

def arrow(x,y,a,b,color=INK,head=5,both=False):
    line(x,y,a,b,color,.78)
    th=atan2(b-y,a-x)
    ends=[(a,b,th)]
    if both: ends.append((x,y,th+3.14159))
    for u,v,ang in ends:
        poly([(u,v),(u-head*cos(ang-.5),v-head*sin(ang-.5)),
              (u-head*cos(ang+.5),v-head*sin(ang+.5))],color,color,.1)

def badge(x,y,i,col=AMBER):
    circle(x,y,8,WHITE,col,1)
    txt(x,y+3,str(i),9,col,True,'center')

def lead(x,y,i,target,col=AMBER):
    line(x,y,*target,col,.8)
    circle(*target,2,col,col,.4)
    badge(x,y,i,col)

def note(x,y,i,title,rows,col=AMBER):
    badge(x+8,y-3,i,col)
    txt(x+22,y,title,10,INK,True)
    for k,row in enumerate(rows): txt(x+22,y+15+13*k,row,9.4,MUTED)

def dimx(x,a,oy,y,s):
    line(x,oy,x,y+2,MUTED,.5)
    line(a,oy,a,y+2,MUTED,.5)
    arrow(x,y,a,y,MUTED,4,True)
    txt((x+a)/2,y-4,s,8.5,MUTED,True,'center')

def dimy(y,b,ox,x,s,side='left'):
    line(ox,y,x,y,MUTED,.5)
    line(ox,b,x,b,MUTED,.5)
    arrow(x,y,x,b,MUTED,4,True)
    txt(x+(6 if side=='left' else -6),(y+b)/2-2,s,8.5,MUTED,True,side)

def header(i,title,subtitle):
    rect(0,0,W,6,TEAL,TEAL,.2)
    txt(32,27,'ПЦП  /  ГОЛОСОВОЙ РОБОТ-ПЕЧАТНИК',9,TEAL,True)
    txt(32,58,f'Угол {i}  /  {title}',27,INK,True)
    txt(32,80,subtitle,11,MUTED)
    txt(720,25,'СО СТОРОНЫ МОТОРА',7.5,MUTED,True,'center')
    rect(682,35,758,75,None,FRAME,1.6)
    line(682,55,758,55,FRAME,.8,(2,2))
    for j,x,y in [(1,682,35),(4,758,35),(2,682,75),(3,758,75)]:
        circle(x,y,8,TEAL if j==i else WHITE,TEAL if j==i else FRAME)
        txt(x,y+3,str(j),8,WHITE if j==i else FRAME,True,'center')
    for x,a in [(32,468),(482,810)]:
        rect(x,100,a,410,BG,RULE,.7,r=9)
    txt(48,123,'План посадки',12,INK,True)
    txt(48,138,'Снизу рамы, как на общем фото со стороны мотора',8.4,MUTED)
    txt(498,123,'Разрез стойки',12,INK,True)
    txt(498,138,'Рама в рабочем положении',8.4,MUTED)
    rect(32,423,810,546,WHITE,RULE,.7,r=8)
    line(421,439,421,532,RULE,.75)
    line(32,560,810,560,RULE,.85)
    txt(32,578,'Эскизы для согласования  •  Размеры в мм  •  ≈ оценка по фото  •  Без масштаба',8.5,MUTED)
    txt(810,578,f'{i} / 4',9,TEAL,True,'right')

def plan(i):
    fx=1 if i in (1,2) else -1
    fy=1 if i in (1,4) else -1
    ox=125 if fx==1 else 373
    oy=213 if fy==1 else 330
    def p(s,t): return ox+fx*s*2.30,oy+fy*t*2.30
    def rr(s,t,a,b,*args,**kw): rect(*p(s,t),*p(a,b),*args,**kw)
    def pp(points,*args): poly([p(*q) for q in points],*args)
    def ll(s,t,a,b,*args): line(*p(s,t),*p(a,b),*args)
    def dd(s,t,r,*args): circle(*p(s,t),r*2.30,*args)
    def call(x,y,j,s,t,col=AMBER): lead(x,y,j,p(s,t),col)

    end=94 if i==4 else 70
    tail=62 if i==4 else 55
    rr(-13,-17,end+5,tail+8,None,FRAME,.65,(4,3),6)
    if i in (1,4):
        outline=[(-6,-6),(end,-6),(end,24),(44,24),(44,tail),(-6,tail)]
    else:
        inner_s=39 if i==3 else 44
        inner_t=23 if i==3 else 24
        outline=[(-1,-6),(end,-6),(end,inner_t),(inner_s,inner_t),(inner_s,tail),
                 (-6,tail),(-6,15),(-1,15)]
    pp(outline,PLASTIC,TEAL,1)
    offset=5 if i in (2,3) else 0
    rr(offset,0,103,20,METAL,FRAME,1)
    rr(0,20,40,tail+11,METAL,FRAME,1)
    for t in (3,17): ll(offset,t,103,t,FRAME,.48)
    for s in (3,37): ll(s,20,s,tail+11,FRAME,.48)
    if i==4:
        for a,b,d,e in [(3,2,14,17),(3,22,14,55),(79,2,92,17)]:
            rr(a,b,d,e,SEAT,TEAL,.8)
        rr(25,5,76,54,GAP,AMBER,.9,(4,2),4)
        dd(50,30,23,None,AMBER,.72,(3,2))
        rr(29,9,71,51,None,FRAME,1,(),3)
        rr(22,24,29,36,METAL,FRAME,.85)
        for s,t in [(33,13),(67,13),(33,47),(67,47)]: dd(s,t,1.3,WHITE,FRAME,.6)
        dd(50,30,3.3,WHITE,FRAME,.75)
        ll(24,30,16,30,AMBER,1,(3,2))
        arrow(*p(16,30),*p(-9,30),AMBER,6)
        call(180,299,1,67,46)
        call(413,254,2,24,30)
        call(164,198,3,84,12,TEAL)
        dimx(p(71,9)[0],p(29,9)[0],p(29,9)[1],175,'42')
    else:
        for a,b,d,e in [(max(3,offset+2),2,21,17),(42,2,67,17),(3,23,36,tail-2)]:
            rr(a,b,d,e,SEAT,TEAL,.7)
        if i==1:
            rr(26,9,39,20,GAP,AMBER,.8,(3,2),2)
            dd(33,15,2,WHITE,FRAME,.75)
            call(270,274,1,33,15)
            call(235,324,2,29,44,TEAL)
            dimy(p(103,0)[1],p(103,20)[1],p(103,0)[0],378,'≈20')
            dimx(p(0,66)[0],p(40,66)[0],p(0,66)[1],382,'≈40')
        if i in (2,3):
            rr(23,-8,35,1,GAP,AMBER,.85,(3,2),1)
            rr(26,-5.5,32,1,METAL,FRAME,.85,(),1)
        if i==2:
            rr(8,5,22,15,GAP,AMBER,.8,(3,2),2)
            dd(15,10,3,WHITE,FRAME,.75)
            call(233,362,1,29,-5)
            call(223,270,2,15,10)
            call(85,315,3,5,2,TEAL)
            dimx(p(0,66)[0],p(40,66)[0],p(0,66)[1],162,'≈40')
            dimy(p(103,20)[1],p(103,0)[1],p(103,0)[0],378,'≈20')
        if i==3:
            rr(45,-11,64,1,GAP,AMBER,.85,(3,2),1)
            rr(49,-3,61,0,METAL,FRAME,.85,(),1)
            rr(53,-8.5,57,-3,METAL,FRAME,.8)
            rr(42,31,63,69,None,BLUE,.7,(4,2),4)
            ll(44,40,44,69,BLUE,.85,(4,2))
            ll(60,40,60,69,BLUE,.85,(4,2))
            dd(52,35,10,METAL,FRAME,.9)
            dd(52,35,3.3,WHITE,FRAME,.8)
            call(326,369,1,29,-5)
            call(212,367,2,55,-8)
            call(185,238,3,52,34,BLUE)
            call(410,316,4,5,2,TEAL)
    for x,col,label,dash in [(49,TEAL,'Опорная полка',()),(149,AMBER,'Выборка',()),
                             (222,FRAME,'Профиль',()),(302,FRAME,'Контур подошвы',(4,3))]:
        line(x,397,x+13,397,col,1.3,dash)
        txt(x+17,400,label,8.4,MUTED)

def stand_base(motor=False):
    rect(516,343,764,360,PLASTIC,TEAL,1,r=3)
    line(513,360,768,360,FRAME,.75,(6,2))
    if motor:
        poly([(536,223),(582,223),(582,252),(574,272),(574,343),(548,343),
              (548,283),(533,306),(519,343),(510,343),(525,276)],PLASTIC,TEAL,1)
        poly([(710,223),(744,223),(755,292),(763,343),(753,343),
              (739,293),(739,343),(717,343),(717,280),(710,263)],PLASTIC,TEAL,1)
        for a,b in [(536,582),(710,744)]: rect(a,223,b,227,SEAT,TEAL,.75)
    else:
        poly([(535,223),(745,223),(745,235),(714,240),(692,257),
              (668,287),(668,311),(701,343),(683,343),(664,329),(664,343),
              (616,343),(616,329),(597,343),(578,343),(612,311),(612,287),
              (587,255),(563,239),(535,235)],PLASTIC,TEAL,1)
        rect(550,223,730,227,SEAT,TEAL,.75)
        rect(535,201,549,223,PLASTIC,TEAL,.85)
        rect(731,205,745,223,PLASTIC,TEAL,.85)
    dimy(223,360,747,788,'H','right')
    line(507,223,778,223,TEAL,.65,(6,3))
    txt(500,239,'База А',8.3,TEAL,True)
    txt(640,383,'Подошва, стойка и рёбра — одна деталь',9,MUTED,False,'center')

def section(i):
    stand_base(i==4)
    if i==4:
        rect(536,193,582,223,METAL,FRAME,.9)
        rect(710,193,750,223,METAL,FRAME,.9)
        rect(580,218,712,324,None,AMBER,.85,(4,2),4)
        rect(606,223,686,234,METAL,FRAME,.9,r=2)
        rect(612,234,681,303,METAL,FRAME,1,r=3)
        rect(594,275,612,292,METAL,FRAME,.85,r=2)
        line(646,176,646,319,FRAME,.75,(6,3))
        arrow(646,199,646,168,MUTED)
        txt(653,171,'Ось мотора',8.5,MUTED)
        poly([(584,274),(566,279),(521,296),(516,319),(568,300),(584,292)],
             GAP,AMBER,.7,(4,2))
        poly([(594,283),(580,283),(567,288),(526,308)],None,AMBER,1,(4,2),False)
        arrow(549,297,526,308,AMBER)
        arrow(699,224,699,303,AMBER,4,True)
        txt(704,266,'h',9,AMBER,True)
        arrow(648,304,648,342,TEAL,4,True)
        txt(654,331,'Зазор',8.4,TEAL)
        lead(665,319,1,(685,258))
        lead(548,267,2,(596,283))
        lead(737,170,3,(730,224),TEAL)
        txt(499,400,'h — выступ мотора с проставкой от базы А.',8.4,MUTED)
        return

    rect(550,201,731,223,METAL,FRAME,.9)
    txt(640,185,'Алюминиевый профиль',9,MUTED,False,'center')
    if i==1:
        rect(614,221,635,236,GAP,AMBER,.85,(3,2),2)
        rect(620,221,629,227,METAL,FRAME,.75,r=2)
        lead(587,260,1,(623,229))
        lead(718,263,2,(703,224),TEAL)
        arrow(554,154,554,183,TEAL)
        txt(564,165,'Вставка сверху',8.7,TEAL)
    if i==2:
        rect(525,198,550,216,GAP,AMBER,.8,(3,2),2)
        rect(534,203,550,212,METAL,FRAME,.85,r=2)
        rect(628,222,652,238,GAP,AMBER,.85,(3,2),2)
        rect(633,221,648,227,METAL,FRAME,.85,r=2)
        lead(515,175,1,(537,207))
        lead(664,266,2,(641,230))
        txt(499,400,'Окно и карман показаны в одном разрезе условно.',8.4,MUTED)
    if i==3:
        rect(514,197,550,216,GAP,AMBER,.85,(3,2),2)
        rect(524,205,552,212,METAL,FRAME,.85,r=2)
        rect(528,202,541,215,METAL,FRAME,.8,r=2)
        rect(544,199,550,216,METAL,FRAME,.8)
        rect(715,207,732,215,METAL,FRAME,.85)
        rect(698,174,722,218,METAL,FRAME,.9,r=3)
        lead(513,175,2,(528,208))
        lead(749,170,3,(711,190),BLUE)
        txt(499,400,'Сечение по серебристой оси. Чёрный болт показан на плане.',8.4,MUTED)

def body(i):
    if i==1:
        note(48,450,1,'Карман под крепёж у стыка',[
            'Центр примерно в 33 мм от торца узкой балки.',
            'Глубина кармана зависит от выступа головки.'])
        note(48,504,2,'Опорные полки и бортики',[
            'Профили ложатся на полки. Наружные бортики',
            'удерживают угол от горизонтального сдвига.'],TEAL)
        txt(437,450,'Что общее у четырёх стоек',10,INK,True)
        for y,s in [(469,'Цельные пластиковые стойки. Рама вставляется сверху.'),
                    (484,'Широкая подошва, посадочная площадка и рёбра.'),
                    (504,'База А — плоскость опоры профилей. H — общая высота'),
                    (519,'от стола до базы А. Высота и размеры подошвы'),
                    (534,'оставлены для согласования.')]:
            txt(437,y,s,9.4,MUTED)
    if i==2:
        note(48,450,1,'Открытое сверху окно под чёрный болт',[
            'Головка проходит через окно при опускании рамы.',
            'По фото вылет ≈6–8 мм, ось ≈25 мм от торца.'])
        note(48,504,2,'Карман на нижней опорной полке',[
            'Под ближайший серебристый крепёж, если',
            'головка выступает за базу А.'])
        note(437,450,3,'Ступенька стыка в плане',[
            'Торец узкой балки отступает от наружной кромки',
            'широкой примерно на 5–6 мм по фото.'],TEAL)
        txt(459,510,'Перед моделированием сверить ширину и вылет',9.4,MUTED)
        txt(459,524,'головки болта, положение окна и величину ступеньки.',9.4,MUTED)
    if i==3:
        note(48,450,1,'Окно под чёрный болт',[
            'На наружном бортике, открыто сверху.',
            'Положение окна повторяет зеркальную посадку угла 2.'])
        note(48,500,2,'Отдельный вырез под серебристый крепёж',[
            'Под шайбу, гайку и выступающую резьбу.',
            'Вылет от грани по фото ≈9 мм. Ось ≈55 мм',
            'от боковой наружной кромки рамы.'])
        note(437,450,3,'Свободная зона ролика и ремня',[
            'Посадочная полка заканчивается до ролика.',
            'Пунктиром показаны обе ветви ремня.'],BLUE)
        note(437,500,4,'Зеркальная посадка угла 2',[
            'Ступенька сохраняется. Размеры обоих вырезов',
            'и зазор вокруг ролика проверяются по месту.'],TEAL)
    if i==4:
        note(48,450,1,'Открытая ниша под мотор и проставку',[
            'Корпус шириной 42 мм, высота 33,07 мм.',
            'Пунктир в плане учитывает круглую проставку.'])
        note(48,500,2,'Боковой проход под разъём и кабель',[
            'Корпус разъёма выступает примерно на 7 мм.',
            'Проход под широкой балкой оставляет место штекеру.'])
        note(437,450,3,'Опоры по краям ниши',[
            'Контур профилей зеркален углу 1. Зелёным',
            'показаны полки под рамой по краям выреза.'],TEAL)
        txt(459,510,'Сверить полный выступ h с проставкой, её диаметр',9.4,MUTED)
        txt(459,524,'и габарит подключённого штекера с изгибом кабеля.',9.4,MUTED)

data=[
    ('Базовая стойка','Прямая посадка с карманом у стыка профилей'),
    ('Стойка со ступенькой','Смещённый стык и выступающий чёрный болт'),
    ('Стойка у ролика','Зеркальная посадка угла 2 с вырезами под крепёж и проходом ремня'),
    ('Стойка у мотора','Зеркальная посадка угла 1 с нишей под мотор, проставку и разъём'),
]
for i,(title,subtitle) in enumerate(data,1):
    header(i,title,subtitle)
    plan(i)
    section(i)
    body(i)
    c.showPage()
c.save()
