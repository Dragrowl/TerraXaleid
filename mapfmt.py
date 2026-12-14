# SPDX-License-Identifier: GPL-3.0-or-later

"""
mapfmt.py — Terraria map file (.map) reader / writer, and the reveal generator.

File layout (mobile & PC 1.4.5.x, revision 68, fileType 1):

    header (variable length, 293 bytes for the sample world):
        int32  33094
        char[7] "relogic"
        byte   fileType = 1
        uint32 revision
        uint64 favorite
        string worldName        (7-bit length prefix + UTF-8)
        int32  worldID
        int32  height
        int32  width
        int16  maxTileID / maxWallID / liquidTypes / skyGradients
               / dirtGradients / rockGradients        (6 int16)
        bool[] tileOptionFlags (maxTileID bits, MSB first)
        bool[] wallOptionFlags (maxWallID bits, MSB first)
        byte[] tileOptionCounts   (1 byte per flagged tile id, else implicit 1)
        byte[] wallOptionCounts

    then ceil(width/64) * ceil(height/64) chunks, row-major over the chunk grid:
        int32 length            0 => the whole chunk is empty (all Type 0)
        byte[length]            zlib stream that inflates to 16384 bytes
                                = 4096 * MapTile{ ushort Type; byte Light; byte Color; }

    inside a chunk: index n -> x = chunkX*64 + (n % 64), y = chunkY*64 + (n / 64)
    i.e. column-major inside the 64x64 block.

    A tile counts as explored when Light > 18; untouched tiles are Type 0 / Light 0.

Type numbering (the map palette index) is 1-based and derived from the option counts:

    tile   : 1    + prefixTile[tileID]
    wall   : 1 + sum(tile counts) + prefixWall[wallID]
    liquid : + 4 entries (water, lava, honey, shimmer)
    sky    : + 256 gradient entries
    dirt   : + 256 (index 0 normal, 255 snow)
    rock   : + 256 (index 0 normal, 255 snow)
    hell   : single entry

    background for an empty cell (MapHelper.GetBackgroundType):
        y <  worldSurface                    -> sky gradient, index = byte(255*y/worldSurface)
        y <  rockLayer                       -> dirt + (255 if snowy else 0)
        y <  underworldLayer (= height - 200)-> rock + (255 if snowy else 0)
        else                                 -> hell
"""
from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field

import numpy as np

REVISION = 68
FILE_VERSION = 33097          # 1.4.6
FILE_VERSIONS = (329, 33094, 33097)  # .map payload: 1.4.5 writes 329; keep the older two for tolerance


@dataclass
class MapHeader:
    raw: bytes
    world_name: str
    world_id: int
    width: int
    height: int
    max_tile_id: int
    max_wall_id: int
    tile_counts: list[int] = field(default_factory=list)
    wall_counts: list[int] = field(default_factory=list)

    # ---- palette bases, derived from the option counts ----
    _tile_prefix: list[int] = field(default_factory=list)
    _wall_prefix: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._tile_prefix = [0] * (self.max_tile_id + 1)
        for i, c in enumerate(self.tile_counts):
            if i + 1 < len(self._tile_prefix):
                self._tile_prefix[i + 1] = self._tile_prefix[i] + c
        self._wall_prefix = [0] * (self.max_wall_id + 1)
        for i, c in enumerate(self.wall_counts):
            if i + 1 < len(self._wall_prefix):
                self._wall_prefix[i + 1] = self._wall_prefix[i] + c

    # tile/wall/liquid/sky/dirt/rock/hell bases
    @property
    def tile_base(self) -> int:
        # The game's .map stores Type as an index into MapHelper.tileLookup, which starts at 0:
        # tile 53 (JungleGrass) is written as 72, not 73. Anything else shifts every tile by one
        # and the map renders as the wrong block (hero plants showing as green mushrooms).
        return 0

    @property
    def wall_base(self) -> int:
        return self.tile_base + sum(self.tile_counts)

    @property
    def liquid_base(self) -> int:
        return self.wall_base + sum(self.wall_counts)

    @property
    def sky_base(self) -> int:
        return self.liquid_base + 4

    @property
    def dirt_base(self) -> int:
        return self.sky_base + 256

    @property
    def rock_base(self) -> int:
        return self.dirt_base + 256

    @property
    def hell_base(self) -> int:
        return self.rock_base + 256

    def tile_type(self, tile_id: int) -> int:
        if 0 <= tile_id < len(self._tile_prefix):
            return self.tile_base + self._tile_prefix[tile_id]
        return self.tile_base

    def wall_type(self, wall_id: int) -> int:
        if 0 <= wall_id < len(self._wall_prefix):
            return self.wall_base + self._wall_prefix[wall_id]
        return self.wall_base

    def sky_type(self, y: int, surface: float) -> int:
        if surface <= 0:
            return self.sky_base
        return self.sky_base + (int(255.0 * y / surface) & 0xFF)


# --------------------------------------------------------------------------- read

def _read_string7(buf: bytes, pos: int) -> tuple[str, int]:
    length = 0
    shift = 0
    while True:
        b = buf[pos]; pos += 1
        length |= (b & 0x7F) << shift
        if not b & 0x80:
            break
        shift += 7
    return buf[pos:pos + length].decode("utf-8"), pos + length


def read_header(data: bytes) -> tuple[MapHeader, int]:
    pos = 0
    version = struct.unpack_from("<i", data, pos)[0]; pos += 4
    if version not in FILE_VERSIONS:
        raise ValueError(f"unsupported map file version {version} (expected one of {FILE_VERSIONS})")
    if data[pos:pos + 7] != b"relogic":
        raise ValueError("not a Terraria map file")
    pos += 7
    file_type = data[pos]; pos += 1
    if file_type != 1:
        raise ValueError(f"unexpected fileType {file_type}")
    revision = struct.unpack_from("<I", data, pos)[0]; pos += 4
    pos += 8                                  # favorite (uint64)
    world_name, pos = _read_string7(data, pos)
    world_id = struct.unpack_from("<i", data, pos)[0]; pos += 4
    height = struct.unpack_from("<i", data, pos)[0]; pos += 4
    width = struct.unpack_from("<i", data, pos)[0]; pos += 4
    max_tile_id, max_wall_id = struct.unpack_from("<hh", data, pos); pos += 4
    pos += 8                                  # liquid / sky / dirt / rock gradient counts

    def bits(n: int) -> list[bool]:
        nonlocal pos
        out = [False] * n
        cur = 0
        mask = 128
        for i in range(n):
            if mask == 128:
                cur = data[pos]; pos += 1; mask = 1
            else:
                mask <<= 1
            if cur & mask == mask:
                out[i] = True
        return out

    tflags = bits(max_tile_id)
    wflags = bits(max_wall_id)
    tcounts = []
    for i in range(max_tile_id):
        if tflags[i]:
            tcounts.append(data[pos]); pos += 1
        else:
            tcounts.append(1)
    wcounts = []
    for i in range(max_wall_id):
        if wflags[i]:
            wcounts.append(data[pos]); pos += 1
        else:
            wcounts.append(1)

    hdr = MapHeader(raw=data[:pos], world_name=world_name, world_id=world_id,
                    width=width, height=height, max_tile_id=max_tile_id,
                    max_wall_id=max_wall_id, tile_counts=tcounts, wall_counts=wcounts)
    return hdr, pos


def chunk_grid(width: int, height: int) -> tuple[int, int]:
    return (width + 63) // 64, (height + 63) // 64


def read_map(path: str) -> tuple[MapHeader, np.ndarray, np.ndarray, np.ndarray]:
    """Returns (header, types, lights, colors) with arrays shaped (width, height)."""
    with open(path, "rb") as fh:
        data = fh.read()
    hdr, pos = read_header(data)
    w, h = hdr.width, hdr.height
    types = np.zeros((w, h), dtype=np.uint16)
    lights = np.zeros((w, h), dtype=np.uint8)
    colors = np.zeros((w, h), dtype=np.uint8)
    ncx, ncy = chunk_grid(w, h)
    idx = np.arange(4096)
    for c in range(ncx * ncy):
        n = struct.unpack_from("<i", data, pos)[0]; pos += 4
        if n <= 0:
            continue
        raw = zlib.decompress(data[pos:pos + n]); pos += n
        if len(raw) != 16384:
            raise ValueError(f"chunk {c} inflated to {len(raw)} bytes, expected 16384")
        a = np.frombuffer(raw, dtype=np.uint8).reshape(4096, 4)
        cx, cy = c % ncx, c // ncx
        x = cx * 64 + (idx % 64)
        y = cy * 64 + (idx // 64)
        ok = (x < w) & (y < h)
        types[x[ok], y[ok]] = a[ok, 0].astype(np.uint16) | (a[ok, 1].astype(np.uint16) << 8)
        lights[x[ok], y[ok]] = a[ok, 2]
        colors[x[ok], y[ok]] = a[ok, 3]
    return hdr, types, lights, colors


# -------------------------------------------------------------------------- write

def build_arrays(hdr: MapHeader, world, light: int = 255) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Turn a World into map Type/Light/Color arrays (does not modify the world)."""
    w, h = world.width, world.height
    if (w, h) != (hdr.width, hdr.height):
        raise ValueError(f"world is {w}x{h} but map header says {hdr.width}x{hdr.height}")

    tiles, walls = world.tiles, world.walls
    types = np.zeros((w, h), dtype=np.uint16)

    # background table, one entry per row
    bg = np.zeros(h, dtype=np.uint16)
    for y in range(h):
        if y < world.surface:
            bg[y] = hdr.sky_type(y, world.surface)
        elif y < world.rock_layer:
            bg[y] = hdr.dirt_base
        elif y < world.underworld_layer:
            bg[y] = hdr.rock_base
        else:
            bg[y] = hdr.hell_base

    tile_lut = np.zeros(max(1, hdr.max_tile_id), dtype=np.uint16)
    for tid in range(hdr.max_tile_id):
        tile_lut[tid] = hdr.tile_type(tid)
    wall_lut = np.zeros(max(1, hdr.max_wall_id), dtype=np.uint16)
    for wid in range(hdr.max_wall_id):
        wall_lut[wid] = hdr.wall_type(wid)

    t = tiles.astype(np.int32)
    wl = walls.astype(np.int32)
    safe_t = np.where((t >= 0) & (t < hdr.max_tile_id), t, 0)
    safe_w = np.where((wl >= 0) & (wl < hdr.max_wall_id), wl, 0)

    # Echo Coating is stored as Tile.invisibleBlock / invisibleWall, not as a paint id.
    # WorldFile.LoadWorldTiles sets those bits and MapHelper.GetTileType bails out with
    # baseType = 0 when invisibleBlock() is true, so the map must fall through to the
    # wall / depth background exactly like an empty cell.
    invisible_block = getattr(world, "invisible_block", None)
    if invisible_block is None:
        invisible_block = np.zeros((w, h), dtype=bool)
    invisible_wall = getattr(world, "invisible_wall", None)
    if invisible_wall is None:
        invisible_wall = np.zeros((w, h), dtype=bool)
    has_tile = (t >= 0) & ~invisible_block
    has_wall = (wl >= 0) & ~invisible_wall

    # Priority follows MapHelper.CreateMapTile: a block wins, then a block-less cell holding enough
    # liquid shows the liquid colour, then the wall, then the depth background.
    liquid_show = np.zeros((w, h), dtype=bool)
    liquid_type = np.zeros((w, h), dtype=np.uint16)
    if getattr(world, "liquids", None) is not None:
        liquid_show = ~has_tile & (world.liquids > world.LIQUID_PAINT_THRESHOLD)
        liquid_type = (hdr.liquid_base + world.liquid_kinds.astype(np.uint16))

    types = np.where(has_tile, tile_lut[safe_t],
                     np.where(liquid_show, liquid_type,
                              np.where(has_wall, wall_lut[safe_w], bg[None, :])))
    lights = np.full((w, h), light, dtype=np.uint8)
    colors = np.zeros((w, h), dtype=np.uint8)
    return types.astype(np.uint16), lights, colors


def write_map(path: str, hdr: MapHeader, types: np.ndarray, lights: np.ndarray,
              colors: np.ndarray, level: int = 9) -> int:
    """Serialise arrays into a .map file. Returns the number of bytes written."""
    w, h = hdr.width, hdr.height
    ncx, ncy = chunk_grid(w, h)
    idx = np.arange(4096)
    buf = bytearray(hdr.raw)
    for c in range(ncx * ncy):
        cx, cy = c % ncx, c // ncx
        x = cx * 64 + (idx % 64)
        y = cy * 64 + (idx // 64)
        ok = (x < w) & (y < h)
        block = np.zeros((4096, 4), dtype=np.uint8)
        t = types[x[ok], y[ok]]
        block[ok, 0] = t & 0xFF
        block[ok, 1] = (t >> 8) & 0xFF
        block[ok, 2] = lights[x[ok], y[ok]]
        block[ok, 3] = colors[x[ok], y[ok]]
        z = zlib.compress(block.tobytes(), level)
        buf += struct.pack("<i", len(z)) + z
    with open(path, "wb") as fh:
        fh.write(buf)
    return len(buf)

# ── 真格式（1.4.6 / map version 329）──────────────────────────────────────────
# 游戏自己写出来的 body 是「裸 deflate + 位域 RLE」，不是 app 里那套 64×64 zlib 块。
# 每条记录第一个字节 b3：
#   bit0  后面跟一个附加字节 b4
#   bit1-3 seg：0=未探索 1=tile 2=liquid 6=深度背景（按行取带） 7=背景带内索引
#   bit4  type 还要跟一个高字节
#   bit5  light 字节存在（不写即视为 255）
#   bit6  run <= 255，跟 1 字节
#   bit7  run >  255，跟 2 字节（小端）
# run 存的是「重复次数 - 1」。

def _emit_run(b3_run_bits: int, run: int, out: bytearray) -> None:
    """Append the run field; b3 already carries bit6/bit7."""
    if not (b3_run_bits & 0xC0):
        return
    if b3_run_bits & 0x80:
        out.append(run & 0xFF)
        out.append((run >> 8) & 0xFF)
    else:
        out.append(run & 0xFF)


def _run_bits(run: int) -> int:
    if run <= 0:
        return 0
    return 0x80 if run > 255 else 0x40


def write_map_rle(path: str, hdr: "MapHeader", types: np.ndarray, lights: np.ndarray,
                  colors: np.ndarray, world=None, level: int = 9) -> int:
    """Serialise into the RLE body the game itself writes (map release 329).

    Writer semantics, straight out of MapHelper.SaveMap:
      Type <  wallPosition  -> seg 1 + (Type - tilePosition)      [tile]
      Type <  liquidPosition-> seg 2 + (Type - wallPosition)      [wall]
      Type <  skyPosition   -> seg 3..5 + (Type - liquidPosition) [liquid]
      Type <  dirtPosition  -> seg 6, no type byte                [sky band]
      Type <  hellPosition  -> seg 7 + band index                 [dirt / rock]
      else                  -> seg 6, no type byte                [hell]
    The reader picks the band from the row (Main.worldSurface / rockLayer /
    UnderworldLayer), so a seg-7 record must carry its index byte.
    """
    w, h = hdr.width, hdr.height
    tile_pos = hdr.tile_base
    wall_pos = hdr.wall_base
    liquid_pos = hdr.liquid_base
    sky_pos = hdr.sky_base
    dirt_pos = hdr.dirt_base
    rock_pos = hdr.rock_base
    hell_pos = hdr.hell_base

    body = bytearray()

    def classify(t):
        """-> (seg, type_byte_or_None, extra_high_bit, b4)"""
        if t <= 0:
            return (0, None, False, 0)
        if t < wall_pos:
            v = t - tile_pos
            return (1, v, v > 255, 0)
        if t < liquid_pos:
            v = t - wall_pos
            return (2, v, v > 255, 0)
        if t < sky_pos:
            v = t - liquid_pos
            if v == 3:
                return (3, None, False, 0x40)   # 蜂蜜：seg 3 + b4 0x40
            return (3 + v, None, False, 0)
        if t < dirt_pos:
            return (6, None, False, 0)       # sky band
        if t < hell_pos:
            v = t - rock_pos if t >= rock_pos else t - dirt_pos
            v = max(0, min(255, v))
            return (7, v, False, 0)          # dirt / rock band index
        return (6, None, False, 0)           # hell band

    for y in range(h):
        x = 0
        while x < w:
            t = int(types[x, y])
            lt = int(lights[x, y])
            seg, tbyte, high, b4 = classify(t)

            run = 0
            while x + run + 1 < w:
                nt = int(types[x + run + 1, y])
                nlt = int(lights[x + run + 1, y])
                nseg, ntbyte, nhigh, nb4 = classify(nt)
                if nseg != seg or nlt != lt or ntbyte != tbyte or nb4 != b4:
                    break
                run += 1

            b3 = (seg << 1) | _run_bits(run)
            if b4:
                b3 |= 0x01
            if tbyte is not None and high:
                b3 |= 0x10
            if lt != 255:
                b3 |= 0x20
            body.append(b3)
            if b3 & 0x01:
                body.append(0x40)
            if tbyte is not None:
                body.append(tbyte & 0xFF)
                if b3 & 0x10:
                    body.append((tbyte >> 8) & 0xFF)
            if lt != 255:
                body.append(lt & 0xFF)
            _emit_run(b3, run, body)

            x += run + 1

    packed = zlib.compress(bytes(body), level)[2:-4]
    blob = bytearray(hdr.raw) + packed
    with open(path, "wb") as fh:
        fh.write(blob)
    return len(blob)


def read_map_rle(path):
    """Decode a version-2 (RLE) .map. Returns (header, types, lights, colors)."""
    with open(path, "rb") as fh:
        data = fh.read()
    hdr, end = read_header(data)
    raw = zlib.decompress(data[end:], -15)
    w, h = hdr.width, hdr.height
    types = np.zeros((w, h), dtype=np.uint16)
    lights = np.full((w, h), 255, dtype=np.uint8)
    colors = np.zeros((w, h), dtype=np.uint8)
    pos = 0
    k = 0
    total = w * h
    while pos < len(raw) and k < total:
        b3 = raw[pos]; pos += 1
        seg = (b3 >> 1) & 7
        paint = 0
        if b3 & 0x01:
            b4 = raw[pos]; pos += 1
            paint = (b4 >> 1) & 0x1F
            if b4 & 0x01:
                pos += 1
        val = 0
        if seg in (1, 2, 7):
            val = raw[pos]; pos += 1
            if b3 & 0x10:
                val |= raw[pos] << 8; pos += 1
        light = 255
        if b3 & 0x20:
            light = raw[pos]; pos += 1
        if b3 & 0x80:
            run = raw[pos] | (raw[pos + 1] << 8); pos += 2
        elif b3 & 0x40:
            run = raw[pos]; pos += 1
        else:
            run = 0
        for n in range(run + 1):
            idx = k + n
            if idx >= total:
                break
            y, x = divmod(idx, w)
            types[x, y] = val
            lights[x, y] = light
            colors[x, y] = paint
        k += run + 1
    return hdr, types, lights, colors
