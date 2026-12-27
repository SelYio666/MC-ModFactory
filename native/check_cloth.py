"""Native fabric regression. Pass a trusted build of factorybullet.dll as argument."""
import ctypes as c, math, sys
from pathlib import Path
dll=(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name('factorybullet.dll')).resolve()
d=c.CDLL(str(dll)); P=c.c_void_p; F=c.POINTER(c.c_float); I=c.c_int
def api(name,ret,*args):
 f=getattr(d,'mf_'+name);f.restype=ret;f.argtypes=args;return f
create=api('create',P,I)
destroy=api('destroy',None,P)
fabric=api('fabric',I,P,F,I)
read=api('read',I,P,I,F,I)
pin=api('pin',I,P,I,F,I)
terrain=api('terrain',I,P,F,I)
step=api('step',I,P,F,I,F,I)
body=api('body',I,P,F)
def pack(data):return (c.c_float*len(data))(*data)
def scene(shape=0,flags=1,n=8,m=6,iterations=[0,6,0,1],mask=0,anchor=False,closed=False,drop=True,slab=0.,steps=181):
 s=create(8);assert s
 xyz=[];faces=[]
 for j in range(m):
  for i in range(n):
   xyz.extend([.05*i,.4-.04*j,.05*j])
   k=j*n+i
   if i*j:faces.extend([k-n-1,k-n,k,k-n-1,k,k-1])
 fixed=[] if drop else list(range(n))
 if closed:
  xyz=[0,.5,0,.2,.5,0,0,.7,0,0,.5,.2]
  faces=[0,2,1,0,1,3,1,2,3,2,0,3]
 count=len(xyz)//3
 assert terrain(s,pack([-2,-1,-2,2,slab,2]),1)==1
 lengths=[1,.06,.08,0,0,1 if closed else 0,.3,0,1,1,1,.95]
 groups=[1,1,1,.5,.5,.5]
 stiffness=[.95,.44,.8]
 anchors=[0,0,1] if anchor else []
 if anchor:
  assert body(s,pack([0,0,0,0,.04,0,0,0,0,0,0,0,0,.4,0,0,0,0,1]))==0
  fixed=[]
 fields=[count,len(faces),len(fixed),len(anchors)//3,shape,0,mask,flags,2,4,.2,.008,0,*lengths,*groups,*iterations,*stiffness,*xyz,*faces,*fixed,*anchors]
 assert fabric(s,pack(fields),len(fields))==0
 result=pack([0.]*(3*count))
 tot=0;miny=100;maxy=-100;drift=0.
 for i in range(steps):
  delta=.2*math.sin(i/60.)
  poses=pack([delta,.4,0,0,0,0,1]) if anchor else None
  for k in fixed:xyz[3*k]=.05*k+delta
  assert pin(s,0,pack(xyz),count)==1
  assert step(s,poses,int(anchor),None,0)>=0
  hits=read(s,0,result,count);assert hits>=0,(i,hits)
  tot+=hits
  y=min(result[1::3]);miny=min(miny,y);maxy=max(maxy,max(result[1::3]))
  assert all(math.isfinite(v) and abs(v)<10 for v in result)
  if fixed:drift=max(drift,max(abs(result[3*k]-xyz[3*k]) for k in fixed))
  if anchor:drift=max(drift,abs(result[0]-delta))
 print('shape',shape,'flags',flags,'closed',closed,'mask',mask,'pins',len(fixed),'anchor',anchor,'drift',round(drift,5),'slab',slab,'hits',tot,'range',round(miny,4),round(maxy,4),'final',round(y,4),flush=True)
 if drop and not anchor:
  assert tot>0 and abs(y-slab)<.045
 if fixed:assert drift<.006
 if anchor:assert drift<.05
 destroy(s)
for j in range(2):
 scene(shape=j)
 scene(shape=j,drop=False)
 scene(shape=j,anchor=True)
scene(flags=7,iterations=[2,6,2,3])
scene(flags=3,drop=False)
scene(flags=3,mask=65535,slab=.125)
scene(closed=True)
scene(closed=True,flags=3)
print('FABRIC_SMOKE_PASS')
