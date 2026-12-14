// SPDX-License-Identifier: GPL-3.0-or-later

using System;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;

namespace TerraXaleid.App;

public partial class App : Application
{
    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);

        // A WPF shell that dies on startup would otherwise vanish without a trace,
        // which is exactly how the first MaterialDesign theme attempt went. Keep the
        // last failure on disk so it can be read after the fact.
        DispatcherUnhandledException += (_, args) =>
        {
            Log(args.Exception);
            MessageBox.Show(args.Exception.Message, "TerraXaleid", MessageBoxButton.OK, MessageBoxImage.Error);
            args.Handled = true;
        };

        // tools: regenerate Assets\theme_preview_*.png from this window, optionally with the
        // Sarkaz display font (kept outside the repository, see .gitignore).
        if (e.Args.Length >= 3 && e.Args[0] == "--render-previews")
        {
            try
            {
                // closing the first preview window would otherwise end the whole app
                ShutdownMode = ShutdownMode.OnExplicitShutdown;
                PreviewRenderer.RenderAll(e.Args[1], e.Args[2]);
                Environment.Exit(0);
            }
            catch (Exception ex)
            {
                Log(ex);
                Console.Error.WriteLine(ex);
                Environment.Exit(1);
            }
        }

        if (Engine.NeedsFirstRunUnpack())
        {
            // The splash is the only window at this point: keep the app alive while it closes,
            // then let StartupUri bring up the main window.
            ShutdownMode previous = ShutdownMode;
            ShutdownMode = ShutdownMode.OnExplicitShutdown;
            try
            {
                Window splash = ShowPreparingSplash();
                splash.Close();
                if (ReferenceEquals(MainWindow, splash)) MainWindow = null;
            }
            finally
            {
                ShutdownMode = previous;
            }
        }
    }

    private static string Lookup(ResourceDictionary? strings, string key, string fallback)
        => strings is not null && strings.Contains(key) && strings[key] is string text ? text : fallback;

    private static Window ShowPreparingSplash()
    {
        DesktopConfig config = DesktopConfig.Load();
        ResourceDictionary? strings = null;
        try
        {
            strings = new ResourceDictionary
            {
                Source = new Uri($"Strings/{config.Language}.xaml", UriKind.Relative),
            };
        }
        catch
        {
            // A missing or broken language file must never block engine preparation.
        }

        var panel = new StackPanel
        {
            Margin = new Thickness(28, 0, 28, 0),
            VerticalAlignment = VerticalAlignment.Center,
        };
        panel.Children.Add(new TextBlock
        {
            Text = Lookup(strings, "App.PreparingTitle", "正在准备引擎"),
            FontSize = 20,
            FontWeight = FontWeights.SemiBold,
            Foreground = new SolidColorBrush(Color.FromRgb(0x1B, 0x1B, 0x1B)),
        });
        panel.Children.Add(new TextBlock
        {
            Text = Lookup(strings, "App.PreparingBody", "首次启动需要解压运行环境（约 30 秒），请稍候。"),
            FontSize = 13,
            Margin = new Thickness(0, 8, 0, 0),
            TextWrapping = TextWrapping.Wrap,
            Foreground = new SolidColorBrush(Color.FromRgb(0x6A, 0x6A, 0x64)),
        });

        var splash = new Window
        {
            Title = "TerraXaleid",
            Width = 420,
            Height = 150,
            WindowStyle = WindowStyle.None,
            ResizeMode = ResizeMode.NoResize,
            WindowStartupLocation = WindowStartupLocation.CenterScreen,
            Topmost = true,
            ShowInTaskbar = false,
            Background = new SolidColorBrush(Color.FromRgb(0xF7, 0xF7, 0xF5)),
            Content = panel,
        };

        splash.Show();
        // Let WPF paint the window before UnpackEngine blocks the UI thread.
        splash.Dispatcher.Invoke(() => { }, DispatcherPriority.Render);
        Engine.Prepare();
        return splash;
    }

    private static void Log(Exception ex)
    {
        try
        {
            string path = Path.Combine(Path.GetTempPath(), "terraxaleid-app-crash.log");
            File.AppendAllText(path, $"[{DateTime.Now:O}] {ex}{Environment.NewLine}{Environment.NewLine}");
        }
        catch (IOException)
        {
            // Logging must never be the thing that crashes the app.
        }
    }
}
