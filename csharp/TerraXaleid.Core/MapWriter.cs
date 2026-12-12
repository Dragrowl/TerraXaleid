using System;
using System.Collections.Generic;
using System.IO;

namespace TerraXaleid.Core;

/// <summary>
/// The one place a PC <c>.map</c> is produced. The header is taken from a real save whenever one
/// is available — that keeps whatever version and option tables the game itself wrote — and the
/// cell data always comes from <see cref="Reveal"/>, which is the rule set the phone build and the
/// Python reference share. Nothing here looks at the <c>.wld</c>.
/// </summary>
public static class MapWriter
{
    /// <summary>Builds a fully revealed map for <paramref name="world"/>.</summary>
    /// <param name="world">The world whose cells are drawn; the file on disk is never touched.</param>
    /// <param name="options">Reveal options; null means the defaults (light 255, level 9).</param>
    /// <param name="templates">
    /// Candidate map files to borrow the header from, best first. A candidate is used only when its
    /// dimensions match the world, because the header repeats them.
    /// </param>
    /// <param name="maxTileId">Tile table size for a freshly created header.</param>
    /// <param name="maxWallId">Wall table size for a freshly created header.</param>
    /// <param name="header">The header actually used.</param>
    /// <param name="template">The file the header came from, or null when a fresh one was created.</param>
    public static byte[] Write(
        World world,
        IEnumerable<string>? templates,
        RevealOptions? options,
        out MapHeader header,
        out string? template,
        int maxTileId = 754,
        int maxWallId = 367)
    {
        ArgumentNullException.ThrowIfNull(world);

        MapHeader? borrowed = null;
        string? source = null;
        if (templates is not null)
        {
            foreach (string path in templates)
            {
                if (string.IsNullOrEmpty(path) || !File.Exists(path)) continue;
                try
                {
                    MapHeader parsed = MapHeader.Parse(File.ReadAllBytes(path), out _);
                    if (parsed.Width != world.Width || parsed.Height != world.Height) continue;
                    borrowed = parsed;
                    source = path;
                    break;
                }
                catch
                {
                    // unreadable or truncated template — try the next one
                }
            }
        }

        header = borrowed ?? MapHeader.Create(
            world.Name, world.WorldId, world.Width, world.Height, maxTileId, maxWallId,
            version: MapHeader.FileVersion);
        template = source;
        return Reveal.Write(header, world, options);
    }
}
