"""按游戏自己的 header 校验我们写出的 Type 编号。

用法：python scripts/verify-map-types.py <world.wld> <reference.map>
参考 map 用游戏写过的那份（同尺寸），它的 header 里带着游戏真实的
tile 槽位计数，tile_type(id) 因此就是游戏认可的编号。
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mapfmt  # noqa: E402
import worldfmt  # noqa: E402

WATCH = {227: "奇异植物", 229: "丛林草", 231: "丛林植物", 232: "丛林藤蔓"}


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    world = worldfmt.load(sys.argv[1])
    hdr, _ = mapfmt.read_header(open(sys.argv[2], "rb").read())
    if (hdr.width, hdr.height) != (world.width, world.height):
        print(f"尺寸不符：map {hdr.width}x{hdr.height} vs world {world.width}x{world.height}")
        return 1

    types, _, _ = mapfmt.build_arrays(hdr, world)
    print(f"world {world.width}x{world.height}  maxTile={hdr.max_tile_id}  tile_base={hdr.tile_base}")
    bad = 0
    for tid, name in WATCH.items():
        idx = np.argwhere(world.tiles == tid)
        if not len(idx):
            print(f"  {tid:>3} {name:<8} 世界里没有")
            continue
        if world.tiles.shape[0] == world.width:
            ix, iy = idx[:, 0], idx[:, 1]
        else:
            iy, ix = idx[:, 0], idx[:, 1]
        got = int(types[ix[0], iy[0]])
        want = hdr.tile_type(tid)
        ok = got == want
        bad += 0 if ok else 1
        print(f"  {tid:>3} {name:<8} {len(ix):>6} 格  type={got:>4}  期望={want:>4}  {'ok' if ok else 'MISMATCH'}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())