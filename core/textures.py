"""Original pixel templates and unchanged project PNG imports."""
import struct
import zlib
from .schema import require

SIGNATURE = b'\x89PNG\r\n\x1a\n'
ICONS = {
    'gem': [
        '       ###    ',
        '      #554#   ',
        '     #54432#  ',
        '    #544332#  ',
        '   #5443332#  ',
        '   #5433332#  ',
        '  #55333321#  ',
        '  #54333221#  ',
        ' #54333221#   ',
        ' #4333221#    ',
        ' #332221#     ',
        ' #22211#      ',
        '  #11##       ',
        '   ##         '],
    'ingot': [
        '       #####  ',
        '      #55554# ',
        '     #544443# ',
        '    #54444432#',
        '   #554444322#',
        '  #5444443221#',
        ' #5555553211# ',
        ' #333332211#  ',
        '#433332211#   ',
        '#22222211#    ',
        ' ########     '],
    'candy': [
        '          ### ',
        '          #54#',
        '     #### #43#',
        '   ##4554#332#',
        '   #544435#2# ',
        '  #54333532#  ',
        '  #43355332#  ',
        '  #33533321#  ',
        ' #3#533322#   ',
        '#543#3221##   ',
        '#432######    ',
        '#32#          ',
        ' ##           ']
}


def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))


def paint(entry, block):
    if any(k in entry for k in ('shape','slot','species')):
        from .pixels import sprite
        return sprite(entry)
    color = bytes.fromhex(entry.get('color', '#52B7A4')[1:])
    palette = {' ': bytes(4)}
    for label, weight in zip('#12345', [-.73, -.53, -.29, 0, .38, .81]):
        palette[label] = bytes(round(c + weight * (c if weight < 0 else 255-c)) for c in color) + b'\xff'
    if block:
        def tile(x, y):
            edge = min(x, 15-x, y, 15-y)
            dist = abs(x-7.5)+abs(y-7.5)
            if edge == 0:
                return '1'
            if edge == 1:
                return '4' if x+y < 15 else '2'
            if dist <= 4:
                return '5' if dist < 3 else ('4' if dist == 3 else '1')
            return '23'[(x*71+y*13+x*y) % 7 != 0]
        rows = [''.join(tile(x,y) for x in range(16)) for y in range(16)]
    else:
        icon = ICONS[entry.get('style', 'gem')]
        rows = [' '*16 for _ in range(16)]
        for i, row in enumerate(icon):
            rows[i+(16-len(icon))//2] = row.center(16)
    data = b''.join(b'\0' + b''.join(palette[ch] for ch in row) for row in rows)
    return SIGNATURE + chunk(b'IHDR', struct.pack('>IIBBBBB', 16,16,8,6,0,0,0)) + chunk(b'IDAT', zlib.compress(data,9)) + chunk(b'IEND', b'')


def texture(folder, entry, block):
    f = folder / 'textures' / (entry['id'] + '.png')
    if not f.exists():
        return paint(entry, block)
    require(f.is_file() and f.resolve().is_relative_to(folder.resolve()) and f.stat().st_size <= 4_194_304,
            f'贴图路径或大小异常 {f.name}')
    data = f.read_bytes()
    return check_png(data, f.name)


def check_png(data, filename, *, model=False, mesh=False):
    limit = 32 if mesh else 4
    require(len(data)<=limit*1024**2, f'贴图不能超过 {limit} MiB')
    msg = f'{filename} 请使用正方形 16 到 512 像素的 8 位 RGB 或 RGBA 非交错 PNG'
    if mesh:
        msg = f'{filename} 请使用 1–4096 像素的 8 位 RGB 或 RGBA 非交错 PNG'
    require(data.startswith(SIGNATURE) and len(data) > 45 and data[12:16] == b'IHDR', msg)
    w,h,bits,mode,compression,flt,interlace = struct.unpack('>IIBBBBB',data[16:29])
    size_ok = 1 <= w <= 512 and 1 <= h <= 512 if model else w == h and w in (16,32,64,128,256,512)
    if mesh:
        size_ok = 1 <= w <= 4096 and 1 <= h <= 4096
    require(size_ok and bits == 8 and mode in (2,6) and
            not (compression or flt or interlace), msg)
    pos, raw = 8, bytearray()
    while pos+12 <= len(data):
        n = int.from_bytes(data[pos:pos+4], 'big')
        kind = data[pos+4:pos+8]
        end = pos+n+12
        require(end <= len(data) and zlib.crc32(data[pos+4:end-4]) == int.from_bytes(data[end-4:end],'big'), msg)
        if kind == b'IDAT':
            raw.extend(data[pos+8:end-4])
        pos = end
        if kind == b'IEND':
            break
    require(pos == len(data) and kind == b'IEND' and n == 0, msg)
    stride = 1 + w*(4 if mode == 6 else 3)
    dec = zlib.decompressobj()
    pixels = dec.decompress(raw, stride*h+1)
    require(dec.eof and len(pixels) == stride*h and max(pixels[::stride]) < 5, msg)
    return data
