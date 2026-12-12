// SPDX-License-Identifier: GPL-3.0-or-later

package io.terraxaleid.core

import java.io.ByteArrayOutputStream
import java.util.zip.Deflater
import java.util.zip.Inflater

/** One cell as the game stores it: a `ushort Type`, a `byte Light`, a `byte Color`. */
class MapData(
    val header: MapHeader,
    val types: ShortArray,
    val lights: ByteArray,
    val colors: ByteArray,
) {
    init {
        require(types.size == lights.size && types.size == colors.size) {
            "type/light/color arrays must be the same length"
        }
    }

    val cellCount: Int get() = types.size

    /** The game treats light <= 18 as unexplored, which is why a black map is really a light issue. */
    fun exploredCount(): Int = lights.count { (it.toInt() and 0xFF) > 18 }

    fun typeAt(x: Int, y: Int): Int = types[x * header.height + y].toInt()
}

/**
 * `.map` body codec, matching `MapHelper.SaveMap` / `LoadMap` of the shipping game.
 *
 * The body is **one raw deflate stream** (no zlib wrapper) that inflates to a
 * per-row bit-field RLE stream. Compressing in 64x64 chunks with a zlib wrapper —
 * what this file used to do — makes the game rename the file to `.map.bad`.
 *
 * Each record starts with a flags byte `b3`:
 *
 * | bit | meaning |
 * |-----|---------|
 * | 0 | a `b4` byte follows (bit 6 of it = honey) |
 * | 1-3 | segment: 0 unexplored, 1 tile, 2 wall, 3-5 liquid, 6 depth band, 7 band index |
 * | 4 | the type needs a high byte |
 * | 5 | a light byte follows (absent means 255) |
 * | 6 | a 1-byte run follows |
 * | 7 | a 2-byte run follows |
 *
 * The run counts *extra* cells beyond the first one; when it is 0 neither bit 6
 * nor bit 7 is set and no run byte is written.
 */
object MapFile {
    /** Kept for compatibility: the old writer's chunk geometry. The RLE body ignores it. */
    const val CHUNK_SIZE = 64
    const val CHUNK_CELLS = CHUNK_SIZE * CHUNK_SIZE      // 4096
    const val CHUNK_BYTES = CHUNK_CELLS * 4              // 16384

    private const val SEG_UNEXPLORED = 0
    private const val SEG_TILE = 1
    private const val SEG_WALL = 2
    private const val SEG_LIQUID = 3
    private const val SEG_BAND = 6
    private const val SEG_BAND_INDEX = 7

    fun read(data: ByteArray): MapData {
        val header = MapHeader.parse(data)
        val w = header.width
        val h = header.height
        val total = Math.multiplyExact(w, h)
        val types = ShortArray(total)
        val lights = ByteArray(total)
        val colors = ByteArray(total)

        val body = inflate(body = data, from = header.raw.size)

        val tileBase = header.tileBase
        val wallBase = header.wallBase
        val liquidBase = header.liquidBase
        val skyBase = header.skyBase
        val dirtBase = header.dirtBase
        val rockBase = header.rockBase
        val hellBase = header.hellBase

        var i = 0
        for (y in 0 until h) {
            var x = 0
            while (x < w) {
                if (i >= body.size) throw TerrariaFormatException("map body ended at row $y, column $x")
                val b3 = body[i].toInt() and 0xFF
                i++

                var b4 = 0
                if (b3 and 0x01 != 0) {
                    if (i >= body.size) throw TerrariaFormatException("map body ended inside b4 at $y/$x")
                    b4 = body[i].toInt() and 0xFF
                    i++
                }

                val seg = (b3 shr 1) and 0x07
                var type = -1
                var liquid = 0
                var sky = 0

                when (seg) {
                    // Liquids carry no type byte: the segment number *is* the liquid index
                    // (honey is 3, folded into seg 3 with b4 bit 6). Only tiles and walls do.
                    SEG_LIQUID, SEG_LIQUID + 1, SEG_LIQUID + 2 -> {
                        liquid = liquidBase + (seg - SEG_LIQUID) + (if (b4 and 0x40 != 0) 3 else 0)
                        type = liquid
                    }
                    SEG_TILE, SEG_WALL -> {
                        if (i >= body.size) throw TerrariaFormatException("map body ended inside type at $y/$x")
                        var v = body[i].toInt() and 0xFF
                        i++
                        if (b3 and 0x10 != 0) {
                            if (i >= body.size) throw TerrariaFormatException("map body ended inside high byte at $y/$x")
                            v = v or ((body[i].toInt() and 0xFF) shl 8)
                            i++
                        }
                        type = if (seg == SEG_TILE) tileBase + v else wallBase + v
                    }
                    SEG_UNEXPLORED -> type = -1
                    SEG_BAND -> {
                        // The game resolves the band from the row itself; keep the "there is
                        // background here" marker so our own read-back stays lossless.
                        sky = skyBase
                        type = sky
                    }
                    SEG_BAND_INDEX -> {
                        if (i >= body.size) throw TerrariaFormatException("map body ended inside band index at $y/$x")
                        val v = body[i].toInt() and 0xFF
                        i++
                        type = dirtBase + v
                    }
                    else -> type = -1
                }

                var light = 255
                if (b3 and 0x20 != 0) {
                    if (i >= body.size) throw TerrariaFormatException("map body ended inside light at $y/$x")
                    light = body[i].toInt() and 0xFF
                    i++
                }

                var run = 0
                if (b3 and 0xC0 != 0) {
                    if (b3 and 0x80 != 0) {
                        if (i + 1 >= body.size) throw TerrariaFormatException("map body ended inside run at $y/$x")
                        run = (body[i].toInt() and 0xFF) or ((body[i + 1].toInt() and 0xFF) shl 8)
                        i += 2
                    } else {
                        if (i >= body.size) throw TerrariaFormatException("map body ended inside run at $y/$x")
                        run = body[i].toInt() and 0xFF
                        i++
                    }
                }

                val count = run + 1
                val end = x + count
                var cx = x
                while (cx < end && cx < w) {
                    val index = cx * h + y
                    types[index] = type.toShort()
                    lights[index] = light.toByte()
                    colors[index] = 0
                    cx++
                }
                x = end
            }
        }

        return MapData(header, types, lights, colors)
    }

    fun write(header: MapHeader, data: MapData, level: Int = 9): ByteArray {
        require(data.header.width == header.width && data.header.height == header.height) {
            "map payload size does not match the header"
        }

        val w = header.width
        val h = header.height

        val tileBase = header.tileBase
        val wallBase = header.wallBase
        val liquidBase = header.liquidBase
        val skyBase = header.skyBase
        val dirtBase = header.dirtBase
        val rockBase = header.rockBase
        val hellBase = header.hellBase

        val body = ByteArrayOutputStream(1 shl 16)

        fun classify(t: Int): IntArray {
            // [seg, typeByte(-1 = none), extraHigh(0/1), b4(0/0x40)]
            if (t <= 0) return intArrayOf(SEG_UNEXPLORED, -1, 0, 0)
            if (t < wallBase) {
                val v = t - tileBase
                return intArrayOf(SEG_TILE, v and 0xFF, if (v > 255) 1 else 0, 0)
            }
            if (t < liquidBase) {
                val v = t - wallBase
                return intArrayOf(SEG_WALL, v and 0xFF, if (v > 255) 1 else 0, 0)
            }
            if (t < skyBase) {
                val v = t - liquidBase
                if (v == 3) return intArrayOf(SEG_LIQUID, -1, 0, 0x40)   // honey
                return intArrayOf(SEG_LIQUID + v, -1, 0, 0)
            }
            if (t < dirtBase) return intArrayOf(SEG_BAND, -1, 0, 0)
            if (t < hellBase) {
                val v = if (t >= rockBase) t - rockBase else t - dirtBase
                return intArrayOf(SEG_BAND_INDEX, v.coerceIn(0, 255), 0, 0)
            }
            return intArrayOf(SEG_BAND, -1, 0, 0)
        }

        for (y in 0 until h) {
            var x = 0
            while (x < w) {
                val index = x * h + y
                val t = data.types[index].toInt() and 0xFFFF
                val light = data.lights[index].toInt() and 0xFF
                val cur = classify(t)

                var run = 0
                while (x + run + 1 < w) {
                    val ni = (x + run + 1) * h + y
                    val nt = data.types[ni].toInt() and 0xFFFF
                    val nl = data.lights[ni].toInt() and 0xFF
                    if (nl != light) break
                    val next = classify(nt)
                    if (next[0] != cur[0] || next[1] != cur[1] || next[2] != cur[2] || next[3] != cur[3]) break
                    run++
                }

                var b3 = (cur[0] shl 1) and 0x0E
                if (cur[3] != 0) b3 = b3 or 0x01
                if (cur[2] != 0) b3 = b3 or 0x10
                if (light != 255) b3 = b3 or 0x20
                if (run > 0) b3 = b3 or (if (run > 255) 0x80 else 0x40)

                body.write(b3)
                if (b3 and 0x01 != 0) body.write(cur[3] and 0xFF)
                if (cur[1] >= 0) {
                    body.write(cur[1] and 0xFF)
                    if (b3 and 0x10 != 0) body.write(((cur[1] shr 8) and 0xFF))
                }
                if (light != 255) body.write(light)
                if (b3 and 0xC0 != 0) {
                    if (b3 and 0x80 != 0) {
                        body.write(run and 0xFF)
                        body.write((run shr 8) and 0xFF)
                    } else {
                        body.write(run and 0xFF)
                    }
                }

                x += run + 1
            }
        }

        val packed = deflateRaw(body.toByteArray(), level)
        val out = ByteArray(header.raw.size + packed.size)
        System.arraycopy(header.raw, 0, out, 0, header.raw.size)
        System.arraycopy(packed, 0, out, header.raw.size, packed.size)
        return out
    }

    /** Inflate the single raw-deflate body that starts at [from]. */
    fun inflate(body: ByteArray, from: Int = 0): ByteArray {
        val inflater = Inflater(true)                     // true = raw deflate, no zlib header
        inflater.setInput(body, from, body.size - from)
        val out = ByteArrayOutputStream(1 shl 20)
        val buffer = ByteArray(1 shl 16)
        try {
            while (!inflater.finished()) {
                val n = inflater.inflate(buffer)
                if (n == 0) {
                    if (inflater.needsInput() || inflater.needsDictionary()) break
                }
                out.write(buffer, 0, n)
            }
        } finally {
            inflater.end()
        }
        return out.toByteArray()
    }

    fun deflateRaw(source: ByteArray, level: Int = 9): ByteArray {
        val deflater = Deflater(level, true)              // true = raw deflate, what the game writes
        deflater.setInput(source)
        deflater.finish()
        val out = ByteArrayOutputStream(source.size / 2 + 64)
        val buffer = ByteArray(8192)
        try {
            while (!deflater.finished()) {
                val n = deflater.deflate(buffer)
                if (n > 0) out.write(buffer, 0, n)
            }
        } finally {
            deflater.end()
        }
        return out.toByteArray()
    }

    @Deprecated("zlib-wrapped chunks are not what the game reads", ReplaceWith("deflateRaw"))
    fun deflate(source: ByteArray, level: Int = 9): ByteArray {
        val deflater = Deflater(level, false)
        deflater.setInput(source)
        deflater.finish()
        val out = ByteArrayOutputStream(source.size)
        val buffer = ByteArray(8192)
        while (!deflater.finished()) {
            val n = deflater.deflate(buffer)
            if (n > 0) out.write(buffer, 0, n)
        }
        deflater.end()
        return out.toByteArray()
    }
}
