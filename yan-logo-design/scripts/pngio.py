#!/usr/bin/env python3
"""pngio.py —— 只用标准库读写 PNG，给 measure.py、appicons.py、kitcheck.py 和测试共用。

读：8 位和 16 位的灰度、灰度加透明、真彩、真彩加透明，1/2/4/8 位的调色板图，带透明色键的，不限行扫描的都行。
Chrome、ImageMagick、sips 导出的 PNG 都在这个范围里。隔行扫描的读不了，会直说，先用
`magick 输入 -interlace none -define png:color-type=6 输出` 转一下。
写：8 位真彩加透明。
"""
import struct
import zlib

CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
SIGNATURE = b"\x89PNG\r\n\x1a\n"


class Image:
    """宽 × 高的 RGBA 像素，每像素 4 个字节，按行排。"""

    def __init__(self, width, height, data=None):
        self.width, self.height = width, height
        self.data = bytearray(data if data is not None else bytes(width * height * 4))
        if len(self.data) != width * height * 4:
            raise ValueError("像素数据和尺寸对不上")

    def pixel(self, x, y):
        i = (y * self.width + x) * 4
        return tuple(self.data[i:i + 4])

    def set_pixel(self, x, y, rgba):
        i = (y * self.width + x) * 4
        self.data[i:i + 4] = bytes(rgba)

    def transparent_pixels(self):
        """alpha 小于 255 的像素个数。"""
        return sum(1 for a in self.data[3::4] if a != 255)


def header(path):
    """只读文件头：(宽, 高, 位深, 颜色类型)。不是 PNG 就抛 ValueError。"""
    with open(path, "rb") as fh:
        head = fh.read(33)
    if head[:8] != SIGNATURE:
        raise ValueError(f"{path} 不是 PNG")
    return struct.unpack(">IIBB", head[16:26])


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def _unfilter(raw, stride, height, bpp):
    out, prev, pos = bytearray(), bytearray(stride), 0
    for _ in range(height):
        kind = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        if kind == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif kind == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif kind == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                left, up_left = (line[i - bpp], prev[i - bpp]) if i >= bpp else (0, 0)
                line[i] = (line[i] + _paeth(left, prev[i], up_left)) & 255
        elif kind != 0:
            raise ValueError(f"不认识的行滤波方式 {kind}")
        out += line
        prev = line
    return out


def _unpack(bits, count, depth):
    """1/2/4 位的样本拆成一个字节一个，高位在前。"""
    per_byte, mask = 8 // depth, 2 ** depth - 1
    out = bytearray(count)
    for i in range(count):
        out[i] = (bits[i // per_byte] >> (8 - depth - (i % per_byte) * depth)) & mask
    return out


def _palette(indices, plte, trns, out):
    if plte is None or len(plte) % 3:
        raise ValueError("调色板图的 PLTE 块缺失或损坏")
    tables = []
    for k in range(4):
        table = bytearray(256)
        for i in range(len(plte) // 3):
            table[i] = plte[i * 3 + k] if k < 3 else (trns[i] if trns and i < len(trns) else 255)
        tables.append(table)
    for k in range(4):
        out[k::4] = indices.translate(bytes(tables[k]))


def read(path):
    """读成一个 Image（RGBA）。"""
    with open(path, "rb") as fh:
        blob = fh.read()
    width, height, depth, ctype = header(path)
    pos, idat, plte, trns, interlace = 8, bytearray(), None, None, 0
    while pos < len(blob):
        length, kind = struct.unpack(">I4s", blob[pos:pos + 8])
        body = blob[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            interlace = body[12]
        elif kind == b"PLTE":
            plte = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
    if interlace:
        raise ValueError(f"{path} 是隔行扫描的 PNG，读不了；先用 magick 另存一遍")
    channels = CHANNELS[ctype]
    bpp = max(1, channels * depth // 8)
    stride = (width * channels * depth + 7) // 8
    flat = _unfilter(zlib.decompress(bytes(idat)), stride, height, bpp)
    n = width * height
    if depth == 16:
        flat, depth = bytearray(flat[0::2]), 8
    if depth == 8:
        if ctype == 6:
            return Image(width, height, flat)
        out = bytearray(n * 4)
        if ctype == 2:
            out[0::4], out[1::4], out[2::4] = flat[0::3], flat[1::3], flat[2::3]
        elif ctype == 0:
            out[0::4] = out[1::4] = out[2::4] = flat
        elif ctype == 4:
            out[0::4] = out[1::4] = out[2::4] = flat[0::2]
            out[3::4] = flat[1::2]
        else:
            _palette(bytes(flat), plte, trns, out)
            return Image(width, height, out)
        if ctype != 4:
            out[3::4] = b"\xff" * n
        if trns is not None and ctype in (0, 2):
            # 透明色键：tRNS 里写着哪一种颜色算透明，没有 alpha 通道
            channels_ = CHANNELS[ctype]
            keys = [trns[i * 2] for i in range(channels_)]  # 取高字节就够：8 位图里低位是 0
            same = bytes(1 for _ in range(n))
            for k in range(channels_):
                column = flat[k::channels_]
                same = bytes(a & b for a, b in zip(same, bytes(v == keys[k] for v in column)))
            out[3::4] = bytes(0 if m else 255 for m in same)
        return Image(width, height, out)
    samples = _unpack(flat, n * channels, depth)
    out = bytearray(n * 4)
    if ctype == 3:
        _palette(samples, plte, trns, out)
    else:
        gray = bytes(v * (255 // (2 ** depth - 1)) for v in samples)
        out[0::4] = out[1::4] = out[2::4] = gray
        out[3::4] = b"\xff" * n
    return Image(width, height, out)


def write(path, image):
    """按 8 位真彩加透明写出去，每行不滤波。"""
    raw = bytearray()
    stride = image.width * 4
    for y in range(image.height):
        raw.append(0)
        raw += image.data[y * stride:(y + 1) * stride]

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    with open(path, "wb") as fh:
        fh.write(SIGNATURE)
        fh.write(chunk(b"IHDR", struct.pack(">IIBBBBB", image.width, image.height, 8, 6, 0, 0, 0)))
        fh.write(chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
        fh.write(chunk(b"IEND", b""))
