"""Corner stands for the PCP frame. Coordinates and all dimensions are in mm."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.cad_deps'))
import cadquery as cq

OUT = ROOT / 'models' / 'frame-supports' / 'four-corners'
H = 150.0
SOLE = 8.0
DECK = 9.0
LIP = 8.0
GAP = 0.6
SETBACK = 5.5
BASE = (-12, -17, 104, 71)

def box(x1, y1, z1, x2, y2, z2):
    return cq.Workplane('XY').box(x2-x1, y2-y1, z2-z1, centered=False).translate((x1,y1,z1))

def disk(x, y, z, radius, height):
    return cq.Workplane('XY').workplane(offset=z).center(x,y).circle(radius).extrude(height)

def wire(points, z):
    return cq.Wire.makePolygon([cq.Vector(x,y,z) for x,y in points], close=True)

def loft(levels):
    return cq.Workplane(obj=cq.Solid.makeLoft([wire(pts,z) for z,pts in levels], ruled=True))

def extrude(points, low, high):
    return cq.Workplane(obj=cq.Solid.extrudeLinear(wire(points, low), [], cq.Vector(0,0,high-low)))

def prism(vertices, vector):
    profile = cq.Wire.makePolygon([cq.Vector(*point) for point in vertices], close=True)
    return cq.Workplane(obj=cq.Solid.extrudeLinear(profile, [], cq.Vector(*vector)))

def rectangle(x1, y1, x2, y2):
    return [(x1,y1),(x2,y1),(x2,y2),(x1,y2)]

def scaled(points, center, ratio):
    cx, cy = center
    return [(cx+ratio*(x-cx), cy+ratio*(y-cy)) for x,y in points]

def pedestal(points, center, taper=0.43):
    bottom = scaled(points,center,0.67)
    core = scaled(points,center,taper)
    return loft([(SOLE-0.4,bottom),(32,core),(H-48,core),(H-DECK+1,points)])

def foot():
    x1,y1,x2,y2 = BASE
    return box(x1,y1,0,x2,y2,SOLE).edges('|Z').fillet(7)

def x_rib(x_outer, x_inner, y, tip_z, thickness=6):
    return prism([(x_outer,y,SOLE-0.4),(x_inner,y,SOLE-0.4),(x_inner,y,tip_z)],
                 (0,thickness,0))

def y_rib(y_outer, y_inner, x, tip_z, thickness=6):
    return prism([(x,y_outer,SOLE-0.4),(x,y_inner,SOLE-0.4),(x,y_inner,tip_z)],
                 (thickness,0,0))

def lip(bottom, top):
    return loft([(H-1,bottom),(H+LIP-2,bottom),(H+LIP,top)])

def x_lip(low, high, y1, y2, side):
    lower = rectangle(low,y1,high,y2)
    if side == 'min':
        lead = rectangle(low,y1,high-1.3,y2)
    else:
        lead = rectangle(low+1.3,y1,high,y2)
    return lip(lower,lead)

def y_lip(low, high, x1, x2, side):
    lower = rectangle(x1,low,x2,high)
    if side == 'min':
        lead = rectangle(x1,low,x2,high-1.3)
    else:
        lead = rectangle(x1,low+1.3,x2,high)
    return lip(lower,lead)

def regular_head(corner):
    inner_x = 39 if corner == 3 else 45
    inner_y = 23 if corner == 3 else 25
    if corner == 1:
        return [(-6,-6),(74,-6),(74,inner_y),(inner_x,inner_y),
                (inner_x,59),(-6,59)]
    front_x = SETBACK-6
    return [(front_x,-6),(74,-6),(74,inner_y),(inner_x,inner_y),
            (inner_x,59),(-6,59),(-6,19),(front_x,19)]

def normal_stand(corner):
    head = regular_head(corner)
    origin = (24,18)
    stand = foot().union(pedestal(head,origin)).union(extrude(head,H-DECK,H))
    for rib in [x_rib(-5,20,7,52),x_rib(80,37,7,48),
                y_rib(-11,12,15,48),y_rib(64,28,15,51)]:
        stand = stand.union(rib)

    front_x = -6 if corner == 1 else SETBACK-6
    stand = stand.union(y_lip(-6,-GAP,front_x,74,'min'))
    if corner == 1:
        stand = stand.union(x_lip(-6,-GAP,-6,59,'min'))
    else:
        stand = stand.union(x_lip(-6,-GAP,19,59,'min'))
        stand = stand.union(x_lip(front_x,SETBACK-GAP,-6,19,'min'))
    if corner != 3:
        stand = stand.union(x_lip(40+GAP,45,29,59,'max'))
        stand = stand.union(y_lip(20+GAP,25,49,74,'max'))
    else:
        stand = stand.union(y_lip(20+GAP,23,65,74,'max'))

    if corner == 1:
        return stand.cut(disk(33,15,H-7,7.0,16))

    black_window = box(22,-11,H-7,39,0.65,H+19)
    stand = stand.cut(black_window)
    if corner == 2:
        return stand.cut(disk(15,10,H-7,7.5,16))

    silver_window = box(43,-13,H-9,67,0.9,H+19)
    roller_keepout = disk(52,35,H-28,13,46)
    belt_keepout = box(39,34,H-24,65,75,H+20)
    return stand.cut(silver_window).cut(roller_keepout).cut(belt_keepout)

def motor_stand():
    outer_arm = [(-6,-6),(29,-6),(29,24),(45,24),(45,62),(-6,62)]
    inner_arm = rectangle(72,-6,96,25)
    stand = foot()
    for plan, center in [(outer_arm,(9,26)),(inner_arm,(82,8))]:
        stand = stand.union(pedestal(plan,center,0.64))
        stand = stand.union(extrude(plan,H-DECK,H))
    for rib in [x_rib(-8,7,6,51),x_rib(34,16,6,47),
                y_rib(62,33,8,52),x_rib(61,79,5,50),
                y_rib(35,13,78,50),y_rib(-12,5,78,49)]:
        stand = stand.union(rib)

    for rim in [x_lip(-6,-GAP,-6,62,'min'), y_lip(-6,-GAP,-6,25,'min'),
                y_lip(-6,-GAP,76,96,'min'), y_lip(20+GAP,25,77,96,'max'),
                x_lip(40+GAP,45,57,62,'max')]:
        stand = stand.union(rim)

    motor_pocket = box(24.0,4,H-46,76.0,56,H+20)
    spacer = disk(50,30,H-13,26,33)
    bare_connector = box(19,21,H-43,33,39,H+20)
    # The passage extends out under the broad rail. Its peaked roof leaves the
    # bearing surface above it intact and avoids a flat, wide overhang.
    cable_profile = [(-14,17,H-48),(-14,43,H-48),(-14,43,H-24),
                     (-14,30,H-11),(-14,17,H-24)]
    cable_tunnel = prism(cable_profile,(50,0,0))
    near_bolt = box(1,-11,H-7,22,0.65,H+20)
    next_bolt = box(23,-11,H-7,42,0.65,H+20)
    return (stand.cut(motor_pocket).cut(spacer).cut(bare_connector).cut(cable_tunnel)
                 .cut(near_bolt).cut(next_bolt))

def orient(stand, num):
    # XY viewed from above, with 4–1 at the far end and 3–2 at the near end.
    if num in (1,2):
        stand = stand.mirror('YZ')
    if num in (1,4):
        stand = stand.mirror('XZ')
    return stand.clean()

NAMES = {
    1:'01_corner_1_plain',
    2:'02_corner_2_offset_bolt',
    3:'03_corner_3_roller_bolts',
    4:'04_corner_4_motor',
}

def make(num):
    return (normal_stand(num) if num!=4 else motor_stand()).clean()

if __name__ == '__main__':
    for num,name in NAMES.items():
        print(f'Building corner {num}',flush=True)
        shape = orient(make(num),num)
        parts = shape.solids().vals()
        assert len(parts)==1 and parts[0].isValid(), f'Invalid geometry in corner {num}'
        cq.exporters.export(shape,str(OUT / f'{name}.step'))
        print(f'{name}: {parts[0].Volume()/1000:.1f} cm3',flush=True)
