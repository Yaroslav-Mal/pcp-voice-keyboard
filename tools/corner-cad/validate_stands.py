from build_stands import *
import json
import math
import zipfile

BASE_DIR = Path(__file__).resolve().parent

def overlap(a, b):
    return sum(s.Volume() for s in a.intersect(b).solids().vals())

def features(corner):
    if corner==1:
        return {'lower fastener':disk(33,15,H-5,4,35)}
    if corner in (2,3):
        refs = {'black bolt':box(26,-8,H-3,35,0.1,H+43)}
        if corner==2:
            refs['lower fastener'] = disk(15,10,H-5,5,35)
        else:
            refs.update({
                'silver washer and stud':box(48,-9.5,H-5,62,0.1,H+43),
                'roller radial envelope':disk(52,35,H-23,10.5,49),
                'moving belt envelope':box(42,37,H-19,63,74,H+19),
            })
        return refs
    return {
        'motor housing':box(29,9,H-39,71,51,H+38),
        'round spacer':disk(50,30,H-7,24,42),
        'motor socket':box(21,23,H-37,29.6,37,H+38),
        'plug and bent cable in opening':box(-13,24,H-39,27,36,H-25),
        'first frame bolt':box(6,-8,H-3,17,0.1,H+43),
        'second frame bolt':box(27,-8,H-3,37,0.1,H+43),
    }

records = {}
for i, filename in NAMES.items():
    path = OUT / f'{filename}.step'
    imported = cq.importers.importStep(str(path))
    solids = imported.solids().vals()
    assert len(solids) == 1 and solids[0].isValid(), (i,'STEP solid invalid')
    bb = solids[0].BoundingBox()
    actual = [bb.xlen,bb.ylen,bb.zlen]
    assert all(math.isclose(value, target, abs_tol=1.e-5)
               for value,target in zip(actual, [116,88,158])), (i,actual)
    assert math.isclose(bb.zmin,0,abs_tol=1.e-5), (i,bb.zmin)
    stand = orient(imported,i)

    # Use long proxy profiles extending past the end of every channel.
    first = SETBACK if i in (2,3) else 0
    y_rail = (0,20,40,98)
    x_rail = (first,0,115,20)
    contacts = {}
    for name,xy in [('narrow rail',x_rail),('wide rail',y_rail)]:
        x1,y1,x2,y2=xy
        inserted = box(x1,y1,H+0.015,x2,y2,H+60)
        collision = overlap(stand,inserted)
        assert collision < 0.02, (i,name,collision)
        contact = overlap(stand,box(x1,y1,H-0.2,x2,y2,H))/0.2
        assert contact > 440, (i,name,contact)
        contacts[name] = round(contact,1)

    collisions = {}
    for name,box_or_cylinder in features(i).items():
        overlap_volume = overlap(stand,box_or_cylinder)
        assert overlap_volume < 0.02, (i,name,overlap_volume)
        collisions[name] = round(overlap_volume,5)

    records[i] = {
        'file':path.name,'solid_count':len(solids),'volume_cm3':round(solids[0].Volume()/1000,1),
        'bounds_mm':[round(x,4) for x in actual],
        'rail_seating_areas_mm2':contacts,'reference_overlap_mm3':collisions,
    }
    print(f'Validated corner {i}: {records[i]}',flush=True)

(BASE_DIR / 'check_report.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
zip_path = OUT.parent / '4_stoiki_PCP_SolidWorks_STEP.zip'
with zipfile.ZipFile(zip_path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as bundle:
    for filename in NAMES.values():
        f = OUT / f'{filename}.step'
        bundle.write(f,f.name)
with zipfile.ZipFile(zip_path) as bundle:
    assert bundle.testzip() is None
    assert bundle.namelist() == [f'{name}.step' for name in NAMES.values()]
print(f'Deliverable {zip_path.name}, {zip_path.stat().st_size} bytes',flush=True)
