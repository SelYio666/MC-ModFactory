"""Resolve a bounded set of Blockbench materials and pack RGBA atlases without Pillow."""
import struct
import zlib
from copy import deepcopy
from .schema import fields, require, number
from .uv import decode, validate_faces
from .textures import chunk as _chunk

MAX_SHEETS=8


def basename(value):
    require(isinstance(value,str),'贴图文件名无效')
    value=value.replace('\\','/').split('/')[-1]
    require(0<len(value)<=160 and value.isprintable(),'贴图文件名无效')
    return value


def texture_info(doc,external):
    entries=doc.get('textures',[])
    require(isinstance(entries,list) and len(entries)<=MAX_SHEETS,'最多支持 8 张 PNG')
    if not entries and external is None:
        return []
    entries=entries or [{}]
    if isinstance(external,str):
        require(len(entries)==1,'多张外置 PNG 需按原文件名提供')
        external={'sheet.png':external}
    if external is None:
        external={}
    require(isinstance(external,dict) and len(external)<=MAX_SHEETS,'贴图选择无效')
    by_name={basename(name).casefold():data for name,data in external.items()}
    require(len(by_name)==len(external),'外置 PNG 同名')
    sheets=[]
    seen=set()
    resolution=doc.get('resolution',{})
    for index,t in enumerate(entries):
        name=basename(t.get('name') or t.get('relative_path') or t.get('path') or f'sheet{index}.png')
        key=name.casefold()
        require(key not in seen,'多张材质同名，请在 Blockbench 中重命名 '+name)
        seen.add(key)
        if len(entries)==len(by_name)==1:
            key=next(iter(by_name))
        if key in by_name:
            encoded=by_name.pop(key)
        else:
            source=t.get('source','')
            require(isinstance(source,str) and source.startswith('data:image/png;base64,'),
                    '请同时选择 .bbmodel 与原始 PNG，缺少 '+name)
            encoded=source.split(',',1)[1]
        raw=decode(encoded)
        w,h=struct.unpack('>II',raw[16:24])
        units=[number(t.get('uv_'+k,resolution.get(k,n)),.001,65536,k,False)
               for k,n in [('width',w),('height',h)]]
        sheets.append(dict(name=name,sheet=encoded,size=(w,h),units=units,
                           refs={str(v) for v in (t.get('id'),t.get('uuid')) if v is not None}))
    require(not by_name,'存在未匹配的 PNG '+', '.join(by_name))
    return sheets


def resolve(ref,info):
    require(type(ref) in (int,str),'面引用了未知贴图')
    token=str(ref).removeprefix('#')
    if not str(ref).startswith('#') and token in map(str,range(len(info))):
        return int(token)
    matches=[i for i,t in enumerate(info) if token in t['refs']]
    require(len(matches)==1,'面引用了未知或重复的贴图 '+token[:48])
    return matches[0]


def map_faces(cube,info,meta):
    require(not cube.get('box_uv',meta.get('box_uv',False)),'请先在 Blockbench 把箱式 UV 转成逐面 UV')
    faces={}
    for side,f in cube.get('faces',{}).items():
        ref=f.get('texture',0)
        if ref is None or ref is False or f.get('enabled') is False:
            continue
        slot=resolve(ref,info)
        units=info[slot]['units']
        uv=f.get('uv')
        require(isinstance(uv,list) and len(uv)==4,'缺少逐面 UV '+side)
        faces[side]=[round(16*number(v,0,units[i%2],side+' UV',False)/units[i%2],7)
                     for i,v in enumerate(uv)]+[f.get('rotation',0)]
        if len(info)>1:
            faces[side].append(slot)
    validate_faces(faces,len(info))
    return faces


def check_layers(model):
    if 'sheets' not in model:
        if 'sheet' in model:
            decode(model['sheet'])
        return int('sheet' in model)
    layers=model['sheets']
    require('sheet' not in model and isinstance(layers,list) and 2<=len(layers)<=MAX_SHEETS,'多贴图模型需 2–8 张 PNG')
    names=set()
    for t in layers:
        fields(t,'name sheet',at='贴图')
        name=basename(t['name'])
        require(name==t['name'] and name.casefold() not in names,'贴图名称重复或包含路径')
        names.add(name.casefold())
        decode(t['sheet'])
    return len(layers)


def unfilter(raw):
    """Reverse all five PNG predictors at the original byte stride, then expand RGB."""
    w,h=struct.unpack('>II',raw[16:24])
    channels=4 if raw[25]==6 else 3
    data=bytearray()
    key=None
    ptr=8
    while ptr<len(raw):
        n=int.from_bytes(raw[ptr:ptr+4],'big')
        kind=raw[ptr+4:ptr+8]
        if kind==b'IDAT':
            data.extend(raw[ptr+8:ptr+8+n])
        if kind==b'tRNS' and channels==3 and n==6:
            key=struct.unpack('>HHH',raw[ptr+8:ptr+14])
        ptr+=12+n
    pixels=zlib.decompress(data)
    stride=w*channels
    prev=bytearray(stride)
    for y in range(h):
        off=y*(stride+1)
        mode=pixels[off]
        row=bytearray(pixels[off+1:off+1+stride])
        if mode:
            for i,v in enumerate(row):
                a=row[i-channels] if i>=channels else 0
                b=prev[i]
                c=prev[i-channels] if i>=channels else 0
                if mode==4:
                    da,db,dc=abs(b-c),abs(a-c),abs(a+b-2*c)
                    pred=a if da<=db and da<=dc else b if db<=dc else c
                else:
                    pred=a if mode==1 else b if mode==2 else (a+b)//2
                row[i]=(v+pred)&255
        prev=row
        if channels==3:
            rgba=bytearray(w*4)
            for c in range(3):
                rgba[c::4]=row[c::3]
            rgba[3::4]=b'\xff'*w
            if key is not None:
                for i in range(w):
                    if tuple(row[3*i:3*i+3])==key:
                        rgba[4*i+3]=0
            yield rgba
        else:
            yield row


def packed(model):
    """Pack a generated copy only. Repeat edge pixels in a one-pixel gutter."""
    raws=[decode(s['sheet']) for s in model['sheets']]
    sizes=[struct.unpack('>II',r[16:24]) for r in raws]
    cols=2 if len(raws)<=4 else 3
    cw=max(w for w,h in sizes)+2
    ch=max(h for w,h in sizes)+2
    width=(cw*cols+15)//16*16
    height=(ch*((len(raws)+cols-1)//cols)+15)//16*16
    pixels=bytearray(height*(1+4*width))
    offsets=[]
    for slot,(raw,(w,h)) in enumerate(zip(raws,sizes)):
        x=slot%cols*cw+1
        y=slot//cols*ch+1
        offsets.append((x,y))
        for j,row in enumerate(unfilter(raw)):
            line=row[:4]+row+row[-4:]
            for iy in range(y+j-int(j==0),y+j+1+int(j==h-1)):
                start=iy*(1+4*width)+1+4*(x-1)
                pixels[start:start+len(line)]=line
    image=(b'\x89PNG\r\n\x1a\n'+_chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,6,0,0,0))+
           _chunk(b'IDAT',zlib.compress(pixels,6))+_chunk(b'IEND',b''))
    out=deepcopy(model)
    del out['sheets']
    for node in out.get('bones',[out]):
        for box in node['boxes']:
            for f in box['faces'].values():
                slot=f.pop()
                for i in range(4):
                    k=i%2
                    f[i]=(16*offsets[slot][k]+f[i]*sizes[slot][k])/(width,height)[k]
    return out,image,raws
