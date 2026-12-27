"""Original procedural sprites and UV skins. No external game images."""
import struct
import zlib


def png(w,h,pixel):
    def chunk(key,data):
        return struct.pack('>I',len(data))+key+data+struct.pack('>I',zlib.crc32(key+data))
    data = b''.join(b'\0'+b''.join(pixel(x,y) for x in range(w)) for y in range(h))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+
            chunk(b'IDAT',zlib.compress(data,9))+chunk(b'IEND',b''))


def shade(c,n):
    return bytes(round(v+(v if n<0 else 255-v)*n) for v in c)+b'\xff'


def sprite(x):
    c=bytes.fromhex(x['color'][1:])
    cells={}
    def at(i,j,t):
        cells[i,j]=shade(c,t) if isinstance(t,(int,float)) else bytes.fromhex(t+'ff')
    def rect(a,b,w,h,t):
        for i in range(a,a+w):
            for j in range(b,b+h):
                at(i,j,t)
    if 'shape' in x:
        shape=x['shape']
        length=10 if shape in ('spear','axe','scythe') else 6
        for i in range(1,length+1):
            at(i,15-i,'95512d'); at(i,16-i,'653d32')
        rect(1,13,2,2,'ffcc68')
        if shape=='axe':
            for i in range(6,15):
                for j in range(1,9):
                    if (i-11)**2+(j-4)**2<=16 and i+j>=12:
                        at(i,j,.78 if i>=13 or j>=7 else (.28 if i+j<=15 else -.12))
            rect(9,4,2,2,'ffce72')
        elif shape=='scythe':
            for i in range(1,15):
                y=round(1+(i-9)**2/13)
                for j in range(y,y+min(i,4)):
                    at(i,j,.7 if j==y else (0 if j<=y+1 else -.37))
            rect(10,3,2,2,'ffca5e')
        else:
            wide={'spear':1,'sword':1,'greatsword':2}[shape]
            for i in range(length,15):
                for d in range(-wide,wide+1):
                    if i+abs(d)>14: continue
                    at(i+d,15-i+d,.8 if d==-wide else .3 if d<=0 else -.22)
                    if d!=wide and i<14: at(i+d+1,15-i+d,.62 if d<0 else .05)
            for k in range(-2,3):
                at(length+k,15-length+k,'ffce70')
                at(length+k,16-length+k,'9a5b32')
            at(length,15-length,.72)
    elif 'slot' in x:
        slot=x['slot']
        if slot=='helmet':
            rect(2,5,12,8,-.2);rect(4,3,8,2,.35);rect(3,4,10,5,.1)
            rect(3,6,10,1,.62);rect(4,9,8,5,'222733')
            rect(7,7,2,4,.25);rect(7,5,2,2,'ffe392')
        elif slot=='chestplate':
            rect(3,5,10,9,-.18);rect(4,5,8,7,.1)
            for i in (1,10):
                rect(i,3,5,5,-.12);rect(i,3,5,1,.68);rect(i,5,5,1,.28)
            rect(6,5,4,2,-.45);rect(7,8,2,2,'ffe290');rect(4,12,8,1,'cd8746')
        elif slot=='leggings':
            for i in (3,9):
                rect(i,4,4,10,-.11);rect(i,5,2,7,.3);rect(i,10,4,1,.68)
            rect(3,3,10,4,.05);rect(3,3,10,1,.64);rect(7,4,2,2,'ffc679')
        else:
            for i in (2,9):
                rect(i+1,5,4,8,.05);rect(i,9,5,4,.27)
                rect(i,5,5,1,.74);rect(i,12,5,1,'a67647')
    else:
        for i in range(3,13):
            for j in range(1,15):
                if ((i-7.5)/(4 if j<6 else 5))**2+((j-8)/7)**2<1:
                    at(i,j,-.45 if (i*7+j*3)%12<3 else .5 if i+j<11 else -.2 if i+j>19 else 0)
        rect(5,7,2,2,'fff5c7');rect(9,7,2,2,'fff5c7')
    def pixel(i,j):
        if (i,j) in cells:return cells[i,j]
        if any(p in cells for p in ((i-1,j),(i,j-1),(i+1,j),(i,j+1))):return shade(c,-.77)
        return bytes(4)
    return png(16,16,pixel)


def skin(x):
    c=bytes.fromhex(x['color'][1:])
    z=x['species']=='zombie'
    cow=x['species']=='cow'
    def pixel(i,j):
        if z and ((j<16 and i>=32) or 32<=j<48 or (j>=48 and (i<16 or i>=48))):
            return bytes(4)
        if z and 8<=i<16 and 8<=j<16:
            if j in (11,12) and i in (9,10,13,14):
                return bytes.fromhex('fff8b5ff')
            return shade(c,-.65 if j in (11,12,15) else -.17)
        if z and 20<=i<28 and 20<=j<32 and abs(i-23.5)+abs(j-24)<3:
            return shade(c,.85)
        if cow and 6<=i<14 and 6<=j<14 and j in (9,10) and i in (6,7,12,13):
            return bytes.fromhex('232033ff')
        value=((i//3)*5+(j//4)*7+(i//6)*(j//5))%9
        return shade(c, .62 if cow and value<4 else .45 if j%8==4 else -.48 if j%8==3 else (value-5)*.055)
    return png(64,64 if z else 32,pixel)
