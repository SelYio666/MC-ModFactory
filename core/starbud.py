"""Starbud / 星芽: original rigid low-poly mascot; Python 3.11, no assets.

Y is up, front is -Z; units are approximately one Minecraft pixel.
demo() returns PMX 2.1 and VMD 0002 bytes without writing any files.
"""
import math
import struct


def demo(*, textured=False) -> tuple[bytes, bytes]:
    pack = struct.pack
    def text(s):
        b = s.encode('utf-8')
        return pack('<i', len(b)) + b
    def sub(a, b):
        return tuple(x - y for x, y in zip(a, b))
    def cross(a, b):
        return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2],
                a[0]*b[1]-a[1]*b[0])
    palette = [
        ('Jade armor', (.08, .79, .62)), ('Mint facets', (.35, .96, .75)),
        ('Porcelain', (.94, .98, .94)), ('Midnight visor', (.025, .075, .12)),
        ('Sunflower', (1., .70, .12)), ('Tangerine', (1., .31, .075)),
        ('Steel joints', (.12, .24, .28)), ('Eye light', (.73, 1., .94)),
    ]
    bones = [('Root', -1, (0, 0, 0)), ('Center', 0, (0, 6, 0)),
             ('Head', 1, (0, 9.25, 0)), ('Arm_L', 1, (2.65, 8.5, 0)),
             ('Arm_R', 1, (-2.65, 8.5, 0)), ('Hand_L', 3, (3.3, 6.5, 0)),
             ('Hand_R', 4, (-3.3, 6.5, 0)), ('Leg_L', 0, (1.2, 5.1, 0)),
             ('Leg_R', 0, (-1.2, 5.1, 0)), ('Wing_L', 1, (2.7, 9.3, .4)),
             ('Wing_R', 1, (-2.7, 9.3, .4))]
    bones.extend([('HandIK',1,(-3.3,6.5,0)),('Pendant',1,(2.15,4.52,-.8))])
    palette.append(('Solar ribbon',(1.,.28,.055)))
    vertices, batches = [], [[] for _ in palette]
    def solid(points, faces, material, bone):
        center = tuple(sum(p[k] for p in points)/len(points) for k in range(3))
        for face in faces:
            for j in range(1, len(face)-1):
                a, b, c = (points[i] for i in (face[0], face[j], face[j+1]))
                normal = cross(sub(b, a), sub(c, a))
                if sum(x*y for x, y in zip(normal, sub(a, center))) < 0:
                    b, c = c, b
                    normal = tuple(-x for x in normal)
                length = math.sqrt(sum(x*x for x in normal))
                assert length > 1e-8, 'Degenerate triangle'
                normal = tuple(x/length for x in normal)
                for p in (a, b, c):
                    batches[material].append(len(vertices))
                    vertices.append(pack('<8fBbf', *p, *normal, 0., 0., 0, bone, 1.))
    def gem(c, r, material, bone, n=8, rings=4):
        points = [(c[0], c[1]-r[1], c[2])]
        for row in range(1, rings):
            lat = -math.pi/2 + math.pi*row/rings
            for i in range(n):
                t = 2*math.pi*i/n
                points.append((c[0]+r[0]*math.cos(lat)*math.cos(t),
                               c[1]+r[1]*math.sin(lat),
                               c[2]+r[2]*math.cos(lat)*math.sin(t)))
        top = len(points)
        points.append((c[0], c[1]+r[1], c[2]))
        faces = [(0, 1+i, 1+(i+1)%n) for i in range(n)]
        for row in range(rings-2):
            a = 1 + row*n
            faces += [(a+i, a+(i+1)%n, a+n+(i+1)%n, a+n+i) for i in range(n)]
        faces += [(top, top-n+i, top-n+(i+1)%n) for i in range(n)]
        solid(points, faces, material, bone)
    def plate(outline, z, depth, material, bone):
        n = len(outline)
        points = [(x, y, z+d) for d in (-depth/2, depth/2) for x, y in outline]
        faces = [tuple(range(n)), tuple(range(n, 2*n))]
        faces += [(i, (i+1)%n, (i+1)%n+n, i+n) for i in range(n)]
        solid(points, faces, material, bone)

    gem((0, 7.2, 0), (2.25, 2.55, 1.35), 0, 1)
    gem((0, 7.65, -1.16), (1.65, 1.5, .35), 1, 1)
    gem((0, 7.8, -1.48), (.65, .65, .18), 4, 1, 8, 2)
    gem((0, 7.8, -1.65), (.26, .3, .08), 7, 1, 6, 2)
    gem((0, 5.25, 0), (1.65, .55, .95), 6, 1)
    gem((0, 9.35, 0), (.75, .65, .75), 6, 2)
    gem((0, 11.15, 0), (2.75, 2.2, 1.65), 2, 2, 10, 4)
    gem((0, 11.45, .35), (2.6, 2.05, 1.4), 0, 2, 10, 4)
    gem((0, 11.1, -1.35), (2.18, 1.4, .52), 3, 2, 10, 4)
    for side in (-1, 1):
        arm, hand, leg, wing = (3, 5, 7, 9) if side == 1 else (4, 6, 8, 10)
        gem((side*.82, 11.35, -1.83), (.38, .57, .14), 7, 2, 6, 4)
        gem((side*1.66, 10.65, -1.72), (.28, .14, .12), 5, 2, 6, 2)
        gem((side*2.62, 11.25, 0), (.37, .7, .75), 4, 2)
        gem((side*2.65, 8.5, 0), (.65, .65, .65), 6, arm)
        gem((side*3.05, 7.5, 0), (.72, 1.2, .72), 0, arm)
        gem((side*3.3, 6.5, 0), (.48, .48, .48), 6, hand)
        gem((side*3.4, 5.85, -.12), (.72, .8, .8), 2, hand)
        gem((side*3.4, 6.05, -.77), (.4, .36, .15), 4, hand, 6, 2)
        gem((side*1.2, 4.3, 0), (.69, 1.05, .72), 6, leg)
        gem((side*1.2, 2.85, 0), (.87, 1.25, .9), 0, leg)
        gem((side*1.2, 2.9, -.8), (.55, .65, .22), 2, leg)
        plate([(side*.25, 0), (side*2.2, 0), (side*2.1, 1.1),
               (side*1.8, 1.45), (side*.6, 1.45)], -.35, 2.3, 0, leg)
        gem((side*1.2, .85, -1.49), (.69, .3, .12), 4, leg, 6, 2)
        plate([(side*2.9, 9.5), (side*3.25, 10.5), (side*5.1, 11.05),
               (side*4.75, 9.75), (side*3.5, 9.15)], .5, .28, 1, wing)
        plate([(side*3.4, 9.55), (side*4.75, 10.65),
               (side*4.4, 9.7)], .31, .12, 4, wing)
    plate([(-.2, 13), (.2, 13), (.28, 14.25), (-.12, 14.25)], 0, .3, 6, 2)
    plate([(-.05, 13.85), (.15, 15.15), (1.25, 16),
           (1.35, 14.85), (.6, 14)], 0, .32, 1, 2)
    plate([(-.1, 13.8), (-1.2, 14.2), (-1.55, 15.2),
           (-.5, 14.95)], .05, .27, 0, 2)
    gem((.05, 13.65, -.2), (.25, .3, .24), 5, 2, 6, 2)
    plate([(-.38, 10.4), (.38, 10.4), (.25, 10.22), (-.25, 10.22)],
          -1.85, .06, 7, 2)

    # Eye morphs and smooth joint examples use the exact exported vertex indices.
    blink = []
    for i, raw in enumerate(vertices):
        x,y,z,*_,bone,_edge = struct.unpack('<8fBbf',raw)
        if i in batches[7] and 10.65 < y < 12 and z < -1.55:
            blink.append((i,.93*(11.35-y)))
        if bone in (3,4) and 7.8 < y < 8.8:
            c = bones[bone][2]
            vertices[i] = raw[:32]+pack('<Bbbf9ff',3,1,bone,.26,*c,*c,*c,1.)
        if bone in (5,6) and 6.2 < y < 6.9:
            vertices[i] = raw[:32]+pack('<B4b4ff',4,bone,bones[bone][1],1,0,.61,.33,.05,.01,1.)
    gem((2.15,4.52,-.8),(.46,.59,.38),4,12,6,3)
    gem((2.15,4.52,-1.1),(.22,.32,.16),5,12,6,2)
    # A connected scarf, not separate triangles. Its top row follows the torso.
    plate([(-1.9,9.15),(1.9,9.15),(1.65,8.49),(-1.65,8.49)],-1.05,.28,5,1)
    first = len(vertices)
    cols, rows = 5, 10
    for j in range(rows):
        for i in range(cols):
            p = (-1.20-.36*i-.25*math.sin(.48*j),9.0-.96*j+.12*math.cos(i),.88+.57*j)
            vertices.append(pack('<8fBbf', *p, 0.,0.,1., i/(cols-1),j/(rows-1),0,1,1.))
            if j and i:
                k = first+j*cols+i
                batches[8].extend([k-cols-1,k-cols,k,k-cols-1,k,k-1])

    # PMX globals: UTF-8; vertex indices uint16; all other indices int8.
    pmx = bytearray(b'PMX ' + pack('<fB8B', 2.1, 8, 1, 0, 2, 1, 1, 1, 1, 1))
    pmx += text('星芽') + text('Starbud') + text('原创低多边形机械小精灵') + text('Original mascot')
    pmx += pack('<i', len(vertices)) + b''.join(vertices)
    indices = [i for batch in batches for i in batch]
    assert len(indices)//3 < 2000 and len(vertices) < 65536
    pmx += pack('<i', len(indices)) + pack(f'<{len(indices)}H', *indices)
    pmx += pack('<i', int(textured))
    if textured:
        pmx += text('solar.png')
        palette[8] = ('Solar ribbon', (1., 1., 1.))
    pmx += pack('<i', len(palette))
    for (name, rgb), batch in zip(palette, batches):
        pmx += text(name) + text(name)
        pmx += pack('<4f3ff3fB', *rgb, 1., .16, .19, .18, 12.,
                    *(v*.65 for v in rgb), 0x0e)
        diffuse = 0 if textured and name=='Solar ribbon' else -1
        pmx += pack('<4ffbbBBB', .04, .10, .12, 1., .6, diffuse, -1, 0, 1, 0)
        pmx += text('') + pack('<i', len(batch))
    pmx += pack('<i', len(bones))
    for name, parent, pivot in bones:
        pmx += text(name) + text(name) + pack('<3fbiH3f', *pivot, parent, 0,
                                              0x003e if name=='HandIK' else 0x001e, 0., .65, 0.)
        if name=='HandIK':
            pmx += pack('<bifibb6f',6,8,.35,1,4,1,-.5,-.5,-1.4,.5,.5,1.4)

    pmx += pack('<i',3)
    pmx += text('blink')+text('Blink')+pack('<BBi',2,1,len(blink))
    for i,dy in blink:
        pmx += pack('<H3f',i,0.,dy,0.)
    pmx += text('pulse')+text('Pulse')+pack('<BBibB28f',4,8,1,7,0,
        .06,.95,1.,1.,*([1.]*24))
    pmx += text('wink')+text('Wink')+pack('<BBibfbf',4,0,2,0,1.,1,.75)
    pmx += pack('<ii',0,2)
    for name,bone,mode,position in [('Anchor',1,0,(2.15,5.8,-.8)),('Charm',12,1,(2.15,4.52,-.8))]:
        pmx += text(name)+text(name)+pack('<bBHB14fB',bone,0,1,0,.34,0.,0.,*position,0.,0.,0.,
                                         .21,.14,.2,.12,.4,mode)
    pmx += pack('<i',1)+text('Pivot')+text('Pivot')+pack('<Bbb24f',0,0,1,2.15,5.8,-.8,0.,0.,0.,
        *([0.]*6),-.9,-.8,-.95,.9,.8,.95,0.,0.,0.,.12,.12,.12)
    pmx += pack('<i',1)+text('Scarf')+text('Scarf')
    pmx += pack('<BbBHBiiffi',0,8,1,0,1,2,0,.24,.065,0)
    pmx += pack('<12f6f4i3f',1,.06,.08,0,0,0,.3,0,1,1,1,.95,1,1,1,.5,.5,.5,1,6,0,0,.94,.42,.45)
    pmx += pack('<ii',0,cols)+pack('<5H',*range(first,first+cols))

    # VMD names are Shift-JIS fixed-width fields; motion uses local deltas.
    def fixed(s, n):
        b = s.encode('shift_jis')
        assert len(b) <= n
        return b.ljust(n, b'\0')
    frames = []
    interpolation = bytes([20]*4 + [20]*4 + [107]*4 + [107]*4)*4
    for frame in range(91):  # 0 and 90 coincide: 3 seconds at 30 fps.
        phase = 2*math.pi*(frame % 90)/90
        wave, sway = math.sin(phase), math.sin(2*phase)
        for name, _, _ in bones:
            pos, axis, angle = (0., 0., 0.), (0., 0., 1.), 0.
            if name == 'Pendant':
                continue
            if name == 'HandIK':
                pos = (-.75-.65*wave,.35+.34*wave,-.6+.3*sway)
            elif name == 'Center':
                pos, angle = (0., .22*(1-math.cos(phase)), 0.), .035*wave
            elif name == 'Head':
                axis, angle = (0., 1., 0.), .10*wave
            elif name.startswith('Arm_'):
                angle = (.24 + .26*wave) * (1 if name.endswith('L') else -1)
            elif name.startswith('Hand_'):
                axis, angle = (1., 0., 0.), -.18 + .26*sway
            elif name.startswith('Wing_'):
                angle = (.16 + .38*wave) * (1 if name.endswith('L') else -1)
            q = tuple(v*math.sin(angle/2) for v in axis) + (math.cos(angle/2),)
            frames.append(fixed(name, 15) + pack('<I3f4f', frame, *pos, *q) + interpolation)
    vmd = fixed('Vocaloid Motion Data 0002', 30) + fixed('星芽', 20)
    vmd += pack('<I', len(frames)) + b''.join(frames)
    values = [(0,0),(9,0),(15,1),(19,1),(25,0),(63,0),(67,1),(71,0),(90,0)]
    vmd += pack('<I',len(values))
    for frame,weight in values:
        vmd += fixed('wink',15)+pack('<If',frame,weight)
    vmd += pack('<4I',0,0,0,3)
    for frame,enabled in ((0,1),(45,0),(65,1)):
        vmd += pack('<IBI',frame,1,1)+fixed('HandIK',20)+pack('<B',enabled)
    return bytes(pmx), vmd


def demo_files():
    from .pixels import png

    # A non-square UV reference. Gold selvedge, diamonds, contrasting tip.
    def weave(x, y):
        u = abs(x - 15.5)
        d = u + abs(y % 32 - 15.5)
        if u >= 14 or y in (113, 114, 122, 123) or d in (10, 11):
            rgb = (255, 206, 74)
        elif d <= 5 or 114 < y < 122:
            rgb = (18, 100, 99)
        else:
            rgb = (246, 74 + (y // 4 % 2)*12, 29)
        return bytes((*rgb, 255))

    model, motion = demo(textured=True)
    return {'starbud.pmx':model, 'idle.vmd':motion, 'solar.png':png(32,128,weave)}


if __name__ == '__main__':
    model, motion = demo()
    print(f'PMX 2.1: {len(model):,} bytes; VMD 0002: {len(motion):,} bytes')
