// SPDX-License-Identifier: GPL-3.0-or-later

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.IO.Compression;
using System.Text.Json;

namespace TerraXaleid;

/// <summary>
/// The bridge to the Python engine (engine_cli.py).
///
/// The C# core is frozen: every world/map decision lives in the Python reference
/// implementation now, and this class only starts <c>python engine_cli.py …</c> and
/// reads the JSON line it prints. Nothing here parses Terraria formats.
/// </summary>
internal static class Engine
{
    public sealed record WorldEntry(
        string File,
        string Name,
        string GuidHex,
        int Width,
        int Height,
        string? SizeLabel,
        string? Difficulty,
        string? Evil,
        bool HardMode,
        bool DefeatedMoonLord);

    private static string? _python;
    private static string? _script;
    private static bool _probed;

    /// <summary>Set TERRAXALEID_PYTHON to override, otherwise the first working candidate wins.</summary>
    public static string? Python
    {
        get
        {
            Probe();
            return _python;
        }
    }

    public static string? Script
    {
        get
        {
            Probe();
            return _script;
        }
    }

    private static void Probe()
    {
        if (_probed) return;
        _probed = true;

        string? env = Environment.GetEnvironmentVariable("TERRAXALEID_PYTHON");
        if (!string.IsNullOrWhiteSpace(env) && File.Exists(env) && Runs(env))
        {
            _python = env;
        }

        if (_python is null)
        {
            foreach (string candidate in PythonCandidates())
            {
                if (File.Exists(candidate) && Runs(candidate))
                {
                    _python = candidate;
                    break;
                }
            }
        }

        _script = LocateScript();
    }

    private static string? _engineRoot;

    /// <summary>
    /// Directory holding engine_cli.py: next to the exe (installer / dev checkout) or, for the
    /// single-file build, unpacked from the embedded engine.zip into %LOCALAPPDATA%.
    /// </summary>
    private static string? EngineRoot()
    {
        if (_engineRoot is not null) return _engineRoot;
        return _engineRoot = FindShippedEngine() ?? UnpackEngine();
    }

    private static string? FindShippedEngine()
    {
        string exeDir = AppContext.BaseDirectory;
        foreach (string probe in new[] { Path.Combine(exeDir, "engine"), exeDir })
        {
            if (File.Exists(Path.Combine(probe, "engine_cli.py"))) return probe;
        }

        var dir = new DirectoryInfo(exeDir);
        for (int i = 0; i < 8 && dir is not null; i++, dir = dir.Parent)
        {
            string candidate = Path.Combine(dir.FullName, "engine");
            if (File.Exists(Path.Combine(candidate, "engine_cli.py"))) return candidate;
            if (File.Exists(Path.Combine(dir.FullName, "engine_cli.py"))) return dir.FullName;
        }
        return null;
    }

    /// <summary>
    /// True while the single-file build still has to unpack its embedded engine.zip on first run.
    /// The window shows a "preparing" splash instead of sitting blank for ~30 s.
    /// </summary>
    public static bool NeedsFirstRunUnpack()
    {
        if (_engineRoot is not null || FindShippedEngine() is not null) return false;
        var asm = typeof(Engine).Assembly;
        string? res = asm.GetManifestResourceNames()
            .FirstOrDefault(n => n.EndsWith("engine.zip", StringComparison.OrdinalIgnoreCase));
        if (res is null) return false;
        string version = asm.GetCustomAttribute<AssemblyFileVersionAttribute>()?.Version
                         ?? asm.GetName().Version?.ToString() ?? "0";
        string root = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "TerraXaleid", "engine-" + version);
        return !File.Exists(Path.Combine(root, "engine_cli.py"));
    }

    /// <summary>Expands the shipped engine if needed; called by the splash screen.</summary>
    public static void Prepare() => _ = EngineRoot();

    private static string? UnpackEngine()
    {
        try
        {
            var asm = typeof(Engine).Assembly;
            string? res = asm.GetManifestResourceNames()
                .FirstOrDefault(n => n.EndsWith("engine.zip", StringComparison.OrdinalIgnoreCase));
            if (res is null) return null;

            // FileVersion (0.1.1.1) not AssemblyVersion (0.1.1.0): two patches on the same
            // base version must not share one unpack directory.
            string version = asm.GetCustomAttribute<AssemblyFileVersionAttribute>()?.Version
                             ?? asm.GetName().Version?.ToString() ?? "0";
            string root = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "TerraXaleid", "engine-" + version);
            string marker = Path.Combine(root, "engine_cli.py");
            if (File.Exists(marker)) return root;

            Directory.CreateDirectory(root);
            using Stream? stream = asm.GetManifestResourceStream(res);
            if (stream is null) return null;
            using var archive = new ZipArchive(stream, ZipArchiveMode.Read);
            foreach (var entry in archive.Entries)
            {
                if (string.IsNullOrEmpty(entry.Name)) continue;
                string target = Path.Combine(root, entry.FullName.Replace('/', Path.DirectorySeparatorChar));
                string? parent = Path.GetDirectoryName(target);
                if (!string.IsNullOrEmpty(parent)) Directory.CreateDirectory(parent);
                entry.ExtractToFile(target, overwrite: true);
            }

            return File.Exists(marker) ? root : null;
        }
        catch
        {
            return null;
        }
    }

    private static IEnumerable<string> PythonCandidates()
    {
        // Bundled first: the installer ships engine\python next to the exe; the single-file build
        // unpacks it into %LOCALAPPDATA% on first run, so no system Python is required either way.
        string? engineDir = EngineRoot();
        if (engineDir is not null)
        {
            string bundled = Path.Combine(engineDir, "python", "python.exe");
            if (File.Exists(bundled)) yield return bundled;
        }

        foreach (string dir in (Environment.GetEnvironmentVariable("PATH") ?? string.Empty)
                 .Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries))
        {
            string exe = Path.Combine(dir.Trim('"'), "python.exe");
            if (File.Exists(exe)) yield return exe;
        }

        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        string programs = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
        string programsX86 = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86);

        foreach (string root in new[] { Path.Combine(local, "Programs", "Python"), programs, programsX86, "C:\\" })
        {
            if (!Directory.Exists(root)) continue;
            IEnumerable<string> dirs;
            try
            {
                dirs = Directory.GetDirectories(root, "Python3*").OrderByDescending(d => d);
            }
            catch
            {
                continue;
            }
            foreach (string dir in dirs)
            {
                string exe = Path.Combine(dir, "python.exe");
                if (File.Exists(exe)) yield return exe;
            }
        }
    }

    private static bool Runs(string exe)
    {
        try
        {
            using var probe = Process.Start(new ProcessStartInfo(exe, "--version")
            {
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                UseShellExecute = false,
                CreateNoWindow = true,
            });
            probe?.WaitForExit(4000);
            return probe is { HasExited: true, ExitCode: 0 };
        }
        catch
        {
            return false;
        }
    }

    private static string? LocateScript()
    {
        string? root = EngineRoot();
        if (root is null) return null;
        string script = Path.Combine(root, "engine_cli.py");
        return File.Exists(script) ? script : null;
    }

    private static (int Code, string Out, string Err) Run(IEnumerable<string> args, int timeoutMs = 180_000)
    {
        if (Python is null) return (-2, string.Empty, "python-not-found");
        if (Script is null) return (-3, string.Empty, "engine-script-not-found");

        var info = new ProcessStartInfo(Python)
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true,
            StandardOutputEncoding = System.Text.Encoding.UTF8,
            StandardErrorEncoding = System.Text.Encoding.UTF8,
        };
        info.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        info.ArgumentList.Add(Script);
        foreach (string arg in args) info.ArgumentList.Add(arg);

        using var process = new Process { StartInfo = info };
        process.Start();
        string stdout = process.StandardOutput.ReadToEnd();
        string stderr = process.StandardError.ReadToEnd();
        if (!process.WaitForExit(timeoutMs))
        {
            try { process.Kill(entireProcessTree: true); } catch { /* already gone */ }
            return (-4, stdout, "timeout");
        }
        return (process.ExitCode, stdout, stderr);
    }

    private static JsonElement? ParseLine(string stdout)
    {
        foreach (string line in stdout.Split('\n').Reverse())
        {
            string trimmed = line.Trim();
            if (trimmed.Length == 0 || trimmed[0] != '{') continue;
            try
            {
                using var doc = JsonDocument.Parse(trimmed);
                return doc.RootElement.Clone();
            }
            catch
            {
                // keep looking: the engine may have printed warnings first
            }
        }
        return null;
    }

    /// <summary>All worlds in <paramref name="worldsDir"/>, or null with a reason.</summary>
    public static WorldEntry[]? List(string worldsDir, out string? error)
    {
        error = null;
        var (code, stdout, stderr) = Run(new[] { "list", worldsDir });
        JsonElement? json = ParseLine(stdout);
        if (json is null || code != 0)
        {
            error = json?.TryGetProperty("error", out var e) == true ? e.GetString()
                  : CodeHint(code, stderr);
            return null;
        }
        if (!json.Value.TryGetProperty("worlds", out JsonElement worlds) || worlds.ValueKind != JsonValueKind.Array)
        {
            error = "engine returned no world list";
            return null;
        }

        var rows = new List<WorldEntry>();
        foreach (JsonElement w in worlds.EnumerateArray())
        {
            if (!w.TryGetProperty("ok", out JsonElement ok) || ok.ValueKind != JsonValueKind.True) continue;
            rows.Add(new WorldEntry(
                Str(w, "file") ?? string.Empty,
                Str(w, "name") ?? "(未命名)",
                Str(w, "guid") ?? string.Empty,
                Int(w, "width"),
                Int(w, "height"),
                Str(w, "size_label"),
                Str(w, "difficulty"),
                Str(w, "evil"),
                Bool(w, "hard_mode"),
                Bool(w, "defeated_moonlord")));
        }
        return rows.ToArray();
    }

    /// <summary>A fully revealed map payload, or null with a reason. World file is never touched.</summary>
    public static byte[]? Reveal(string worldPath, IEnumerable<string> templates, out string? error)
    {
        error = null;
        string temp = Path.Combine(Path.GetTempPath(), $"terraxaleid-{Guid.NewGuid():N}.map");
        try
        {
            var args = new List<string> { "reveal", worldPath, "--out", temp };
            foreach (string template in templates.Take(6))
            {
                if (string.IsNullOrEmpty(template)) continue;
                args.Add("--template");
                args.Add(template);
            }

            var (code, stdout, stderr) = Run(args);
            JsonElement? json = ParseLine(stdout);
            if (code != 0 || !File.Exists(temp))
            {
                error = json?.TryGetProperty("error", out var e) == true ? e.GetString()
                      : CodeHint(code, stderr);
                return null;
            }
            return File.ReadAllBytes(temp);
        }
        finally
        {
            try { if (File.Exists(temp)) File.Delete(temp); } catch { /* best effort */ }
        }
    }

    private static string CodeHint(int code, string stderr) => code switch
    {
        -2 => "找不到 Python：请安装 Python 3.10+ 或设置 TERRAXALEID_PYTHON 指向 python.exe",
        -3 => "引擎文件缺失：安装版请重新安装；单文件版会解压到 %LOCALAPPDATA%\\TerraXaleid，请确认该目录可写",
        -4 => "Python 引擎超时",
        _ => string.IsNullOrWhiteSpace(stderr) ? $"引擎退出码 {code}" : stderr.Trim(),
    };

    private static string? Str(JsonElement e, string name)
        => e.TryGetProperty(name, out JsonElement v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    private static int Int(JsonElement e, string name)
        => e.TryGetProperty(name, out JsonElement v) && v.TryGetInt32(out int i) ? i : 0;

    private static bool Bool(JsonElement e, string name)
        => e.TryGetProperty(name, out JsonElement v) && v.ValueKind == JsonValueKind.True;
}
