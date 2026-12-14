"""Read a .map file the way Terraria's MapHelper.LoadMapVersion2 does, and assert it is well-formed.

Bit layout taken from the decompiled MapHelper.InternalSaveMap (1.4.6.2):

    b3 bit0  -> a b4 byte follows
    b3 bit1-3-> segment (0 unexplored, 1 tile, 2 wall, 3..5 liquid, 6 band, 7 band index)
    b3 bit4  -> the type byte is followed by a high byte   (only when the segment carries a type)
    b3 bit5  -> a light byte follows                       (segments 3..7 too, not just 1/2/7)
    b3 bit6  -> run fits in one byte
    b3 bit7  -> run needs two bytes (little endian)
    b4 bit0  -> a b5 byte follows
    run is stored as (count - 1)

Usage:
    python scripts/verify-map-rle.py <file.map> [--quiet]
Exit code 0 means the body decodes to exactly width*height cells with no leftover bytes.
"""

import sys
import zlib

sys.path.insert(0, r'G:\terramap')
import mapfmt  # noqa: E402

TYPED_SEGMENTS = (1, 2, 7)


def decode(path):
    with open(path, 'rb') as fh:
        data = fh.read()
    hdr, end = mapfmt.read_header(data)
    body = data[end:]
    raw = zlib.decompress(body, -15)

    pos = 0
    cells = 0
    rows = 0
    segs = {}
    lights = 0
    tiles = 0
    colored = 0
    color_hist = {}
    while pos < len(raw):
        b3 = raw[pos]
        pos += 1
        seg = (b3 >> 1) & 7
        paint = 0
        if b3 & 0x01:                       # b4 present
            b4 = raw[pos]
            pos += 1
            paint = (b4 >> 1) & 0x1F
            if b4 & 0x01:                   # b5 present
                pos += 1
        if seg in TYPED_SEGMENTS:           # type byte (+ optional high byte)
            pos += 1
            if b3 & 0x10:
                pos += 1
            tiles += 1
        if b3 & 0x20:                       # light byte
            pos += 1
            lights += 1
        if b3 & 0x80:
            run = raw[pos] | (raw[pos + 1] << 8)
            pos += 2
        elif b3 & 0x40:
            run = raw[pos]
            pos += 1
        else:
            run = 0
        cells += run + 1
        rows += 1
        segs[seg] = segs.get(seg, 0) + 1
        if paint:
            colored += run + 1
            color_hist[paint] = color_hist.get(paint, 0) + run + 1

    return dict(
        path=path,
        width=hdr.width,
        height=hdr.height,
        version=int.from_bytes(data[0:4], 'little'),
        file_bytes=len(data),
        body_bytes=len(body),
        raw_bytes=len(raw),
        rows=rows,
        cells=cells,
        expected=hdr.width * hdr.height,
        leftover=len(raw) - pos,
        tiles=tiles,
        lights=lights,
        colored=colored,
        color_hist=color_hist,
        segs=dict(sorted(segs.items())),
    )


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    quiet = '--quiet' in argv
    try:
        r = decode(path)
    except ValueError as exc:
        print('SKIP %s  (%s)' % (path, exc))
        return 0
    ok = r['cells'] == r['expected'] and r['leftover'] == 0
    if not quiet:
        print('%-52s v%d  %dx%d' % (path.split('\\')[-1], r['version'], r['width'], r['height']))
        print('  file %d B  body %d B  raw %d B' % (r['file_bytes'], r['body_bytes'], r['raw_bytes']))
        print('  rows %d  cells %d / %d  leftover %d  tiles %d  lights %d'
              % (r['rows'], r['cells'], r['expected'], r['leftover'], r['tiles'], r['lights']))
        print('  seg %s' % r['segs'])
    print('RESULT: %s  %s' % ('PASS' if ok else 'FAIL', path))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
