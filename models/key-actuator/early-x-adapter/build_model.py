from pathlib import Path
import cadquery as cq
import json
P=Path(__file__).parent
# mm; photo estimates, not measured mounting geometry
spacing_x=14.0
spacing_y=18.0
thickness=5.0
# Local XY is the mounting face. +Y points up, +Z away from metal.
body=cq.Workplane('XY').center(7,2).rect(28,44).extrude(thickness).edges('|Z').fillet(2)
# Lower left datum, lower right horizontal adjustment, upper left vertical adjustment.
body=body.cut(cq.Workplane('XY').circle(2.1).extrude(thickness))
body=body.cut(cq.Workplane('XY').center(spacing_x,0).slot2D(7,4.2,0).extrude(thickness))
body=body.cut(cq.Workplane('XY').center(0,spacing_y).slot2D(7,4.2,90).extrude(thickness))
# Relief opposite the large existing access opening; position provisional.
body=body.cut(cq.Workplane('XY').center(5,11).circle(4).extrude(thickness))
# Standard interface to a future separate finger guide, below existing metal.
for x in [0,14]:
    body=body.cut(cq.Workplane('XY').center(x,-12).circle(1.7).extrude(thickness))
assert body.val().isValid() and len(body.solids().vals())==1
cq.exporters.export(body,str(P/'X_adapter_DRAFT.step'))
cq.exporters.export(body,str(P/'X_adapter_DRAFT.stl'),tolerance=0.03,angularTolerance=0.1)
back=cq.importers.importStep(str(P/'X_adapter_DRAFT.step'))
assert back.val().isValid()
assert abs(back.val().Volume()-body.val().Volume())<0.01
(P/'validation.json').write_text(json.dumps({'solid_valid':True,'solids':1,'step_reimport':True,'volume_mm3':body.val().Volume(),'envelope_mm':[28,44,5],'mounting_dimensions':'PHOTO ESTIMATES; physically unverified'},indent=2))
# Orthographic engineering preview generated directly from the BRep.
svg=cq.exporters.getSVG(body.val(),opts={'width':800,'height':800,'projectionDir':(0,0,1),'showAxes':False,'showHidden':False,'strokeWidth':1.2})
(P/'front_view.svg').write_text(svg)
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle
fig,ax=plt.subplots(figsize=(5,7))
ax.add_patch(FancyBboxPatch((-7,-20),28,44,boxstyle='round,pad=0,rounding_size=2',facecolor='#bce4e8',edgecolor='black'))
for x,y,r in [(0,0,2.1),(5,11,4),(0,-12,1.7),(14,-12,1.7)]:
 ax.add_patch(Circle((x,y),r,facecolor='white',edgecolor='black'))
for x,y,w,h in [(14,0,7,4.2),(0,18,4.2,7)]:
 ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0,rounding_size=2.1',facecolor='white',edgecolor='black'))
ax.set_xlim(-11,25);ax.set_ylim(-24,29);ax.set_aspect('equal');ax.set_xlabel('мм');ax.set_ylabel('мм');ax.grid(alpha=0.2)
ax.set_title('Переходник X — ПРИМЕРКА\n28 × 44 × 5 мм')
fig.savefig(P/'preview.png',dpi=160,bbox_inches='tight');plt.close(fig)
