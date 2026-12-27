"""Per-face UV import for Blockbench cubes. Never resolve a path from JSON."""
import base64
import zlib
from .schema import number, require
from .textures import check_png

SIDES = ('north','south','west','east','up','down')


def decode(sheet):
    require(isinstance(sheet,str) and 0<len(sheet)<=2_000_000,'模型 PNG 需小于 1.5 MB')
    try:
        raw=base64.b64decode(sheet,validate=True)
        return check_png(raw,'模型贴图',model=True)
    except (ValueError,zlib.error) as exc:
        raise ValueError('模型贴图需要 1–512 像素的 8 位 RGB/RGBA 非交错 PNG') from exc


def validate_faces(faces,count=1):
    require(isinstance(faces,dict) and faces and faces.keys()<=set(SIDES),'贴图方块需要 1–6 个有效面')
    for side,uv in faces.items():
        require(isinstance(uv,list) and len(uv)==(6 if count>1 else 5),side+' UV 字段数量不正确')
        if count>1:
            number(uv[5],0,count-1,side+' 贴图索引')
        for v in uv[:4]:
            number(v,0,16,side+' UV',False)
        require(type(uv[4]) is int and uv[4] in (0,90,180,270),side+' 旋转角仅支持 0/90/180/270')
