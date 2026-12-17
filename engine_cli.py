#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Engine CLI for the Windows shell.

The WPF app no longer links the C# core; it shells out to this file with the
system Python. Everything is line-oriented JSON on stdout so the shell never has
to parse prose.

  python engine_cli.py list   <worlds-dir>
  python engine_cli.py meta   <world.wld>
  python engine_cli.py reveal <world.wld> --out <map> [--template <map>[,<map>...]]

Exit codes: 0 ok, 3 world/map problem (message in JSON under "error").
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mapfmt  # noqa: E402
import worldfmt  # noqa: E402


def _force_utf8_stdio() -> None:
    """Windows pipes default to the ANSI code page (cp936 …); the shell decodes UTF-8."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001 - pytest capture objects may not support it
            pass


_force_utf8_stdio()


def _emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _fail(message: str) -> int:
    _emit({"ok": False, "error": message})
    return 3


def cmd_list(args: argparse.Namespace) -> int:
    """Every .wld in a directory with the fields the world list shows, in one process."""
    rows = []
    try:
        names = sorted(os.listdir(args.dir))
    except Exception as exc:  # noqa: BLE001 - the shell shows the message verbatim
        return _fail(str(exc))

    for name in names:
        if not name.lower().endswith(".wld"):
            continue
        path = os.path.join(args.dir, name)
        try:
            meta = worldfmt.read_meta(path)
        except Exception as exc:  # noqa: BLE001 - one broken world must not hide the rest
            rows.append({"ok": False, "file": name, "error": str(exc)})
            continue
        rows.append({
            "ok": True,
            "file": name,
            "guid": meta["guid"],
            "name": meta["name"],
            "world_id": meta["world_id"],
            "width": meta["width"],
            "height": meta["height"],
            "size_label": meta.get("size_label"),
            "difficulty": meta.get("difficulty_label"),
            "evil": meta.get("evil"),
            "world_surface": meta.get("world_surface"),
            "rock_layer": meta.get("rock_layer"),
            "hard_mode": meta.get("hard_mode"),
            "defeated_moonlord": meta.get("defeated_moonlord"),
        })

    _emit({"ok": True, "count": len(rows), "worlds": rows})
    return 0


def cmd_meta(args: argparse.Namespace) -> int:
    try:
        meta = worldfmt.read_meta(args.world)
        world = worldfmt.load(args.world)
    except Exception as exc:  # noqa: BLE001
        return _fail(str(exc))

    _emit({
        "ok": True,
        "name": meta["name"],
        "guid": meta["guid"],
        "world_id": meta["world_id"],
        "width": world.width,
        "height": world.height,
        "surface": world.surface,
        "rock_layer": world.rock_layer,
        "underworld_layer": world.underworld_layer,
        "difficulty": meta.get("difficulty_label"),
        "evil": meta.get("evil"),
    })
    return 0


def _pick_template(paths: list[str], width: int, height: int):
    """Borrow the header from a real save of the same size (keeps version + option tables)."""
    for path in paths:
        if not path or not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as fh:
                header, _ = mapfmt.read_header(fh.read())
        except Exception:  # noqa: BLE001 - a broken template just gets skipped
            continue
        if header.width == width and header.height == height:
            return header, path
    return None, None


def cmd_reveal(args: argparse.Namespace) -> int:
    try:
        world = worldfmt.load(args.world)
    except Exception as exc:  # noqa: BLE001
        return _fail(str(exc))

    templates = [p for chunk in (args.template or []) for p in chunk.split(",") if p]
    header, source = _pick_template(templates, world.width, world.height)
    if header is None:
        return _fail("这个角色还没有地图底图：先用游戏打开这个世界一次（进世界再退出），再回来点亮。")

    try:
        types, lights, colors = mapfmt.build_arrays(header, world, light=args.light)
        written = mapfmt.write_map_rle(args.out, header, types, lights, colors, level=args.level)
    except Exception as exc:  # noqa: BLE001
        return _fail(str(exc))

    _emit({
        "ok": True,
        "bytes": written,
        "cells": int(world.width) * int(world.height),
        "width": world.width,
        "height": world.height,
        "template": source,
        "out": os.path.abspath(args.out),
    })
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="engine_cli", description="TerraXaleid Python engine")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="all worlds in a directory -> json array")
    p_list.add_argument("dir")
    p_list.set_defaults(func=cmd_list)

    p_meta = sub.add_parser("meta", help="world header -> json")
    p_meta.add_argument("world")
    p_meta.set_defaults(func=cmd_meta)

    p_reveal = sub.add_parser("reveal", help="write a fully revealed .map")
    p_reveal.add_argument("world")
    p_reveal.add_argument("--out", required=True)
    p_reveal.add_argument("--template", action="append", default=[],
                          help="candidate map files to borrow the header from (repeatable or comma separated)")
    p_reveal.add_argument("--light", type=int, default=255)
    p_reveal.add_argument("--level", type=int, default=9)
    p_reveal.set_defaults(func=cmd_reveal)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:  # noqa: BLE001 - never traceback into the shell
        return _fail(f"{type(exc).__name__}: {exc}")


if __name__ == "__main__":
    sys.exit(main())
