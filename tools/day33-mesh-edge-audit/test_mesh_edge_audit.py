#!/usr/bin/env python3
"""Self-test: clean box, micro-edge grid, slivers, open/degenerate shells."""
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import mesh_edge_audit as m

checks = 0
def ok(cond, msg):
    global checks
    checks += 1
    assert cond, msg

def box_tris(x0,y0,z0,x1,y1,z1):
    c=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),
       (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    f=[(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),
       (1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]
    return [tuple(c[i] for i in t) for t in f]

def write_binary(path, tris):
    with open(path,"wb") as fh:
        fh.write(b"\0"*80); fh.write(struct.pack("<I",len(tris)))
        for t in tris:
            fh.write(struct.pack("<12fH",0,0,1,*t[0],*t[1],*t[2],0))

# clean 4mm cube: 18 unique edges (12 cube + 6 face diagonals), all shared x2
r = m.audit(box_tris(0,0,0,4,4,4))
ok(r["unique_edges"] == 18, r)
ok(r["boundary_edges"] == 0 and r["nonmanifold_edges"] == 0, r)
ok(r["edge_mm"]["min"] == 4.0 and abs(r["edge_mm"]["max"]-5.657) < 0.01, r)
ok(r["verdict"] == "WARN" and r["long_edges"] == 6, r)  # diagonals > 5mm
r = m.audit(box_tris(0,0,0,4,4,4), long_mm=10)
ok(r["verdict"] == "PASS" and not r["reasons"], r)

# micro-edge grid: 0.02mm tessellated patch (scan noise) -> FAIL
tris=[]
n=10; step=0.02
for i in range(n):
    for j in range(n):
        x,y=i*step,j*step
        tris.append(((x,y,0),(x+step,y,0),(x+step,y+step,0)))
        tris.append(((x,y,0),(x+step,y+step,0),(x,y+step,0)))
r=m.audit(tris)
ok(r["micro_edges"] == r["unique_edges"], r)
ok(r["verdict"]=="FAIL" and any("micro" in x for x in r["reasons"]), r)
ok(r["histogram_mm"]["0.01-0.05"] > 0, r)

# sliver strip: 10mm long, 0.1mm wide triangles -> aspect ~100
tris=[((0,0,0),(10,0,0),(10,0.1,0)),((0,0,0),(10,0.1,0),(0,0.1,0))]
r=m.audit(tris)
ok(r["sliver_triangles"]==2 and r["max_aspect"]>50, r)
ok(r["verdict"]=="FAIL", r)

# open shell (single triangle) + degenerate triangle
r=m.audit([((0,0,0),(1,0,0),(0,1,0))])
ok(r["boundary_edges"]==3 and r["verdict"]=="WARN", r)
r=m.audit([((0,0,0),(1,0,0),(1,0,0))]*50 + box_tris(0,0,0,4,4,4))
ok(r["degenerate_triangles"]==50 and r["verdict"]=="FAIL", r)

# percentile helper + empty input
ok(m.percentile([1,2,3,4,5],0.5)==3, "median")
try:
    m.audit([]); ok(False,"empty should raise")
except ValueError:
    ok(True,"empty raises")

with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    write_binary(td/"cube.stl", box_tris(0,0,0,4,4,4))
    r=subprocess.run([sys.executable,str(HERE/"mesh_edge_audit.py"),
                      str(td/"cube.stl"),"--long","10","--json"],
                     capture_output=True,text=True)
    ok(r.returncode==0, r.stderr)
    ok(json.loads(r.stdout)[0]["verdict"]=="PASS","cli json")
    # ASCII path
    asc=td/"tri.stl"
    asc.write_text("solid t\n facet normal 0 0 1\n  outer loop\n"
                   "   vertex 0 0 0\n   vertex 2 0 0\n   vertex 0 2 0\n"
                   "  endloop\n endfacet\nendsolid t\n")
    r=subprocess.run([sys.executable,str(HERE/"mesh_edge_audit.py"),str(asc)],
                     capture_output=True,text=True)
    ok(r.returncode==0 and "boundary" in r.stdout, r.stdout+r.stderr)
    r=subprocess.run([sys.executable,str(HERE/"mesh_edge_audit.py"),
                      str(td/"nope.stl")],capture_output=True,text=True)
    ok(r.returncode==1 and "ERROR" in r.stderr,"missing")
    r=subprocess.run([sys.executable,str(HERE/"mesh_edge_audit.py"),"--help"],
                     capture_output=True,text=True)
    ok(r.returncode==0 and "micro" in r.stdout,"help")

print(f"PASS {checks} checks")
