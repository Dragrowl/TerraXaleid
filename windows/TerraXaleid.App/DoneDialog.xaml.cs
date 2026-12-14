// SPDX-License-Identifier: GPL-3.0-or-later
using System.Windows;
using System.Windows.Input;

namespace TerraXaleid.App;

/// <summary>Result popup shown after a reveal: what was written, then share / undo / close.</summary>
public partial class DoneDialog : Window
{
    private readonly Action? _onShare;

    public DoneDialog(IReadOnlyList<DoneItem> items, Action? onShare, Action? onUndo)
    {
        InitializeComponent();
        ItemList.ItemsSource = items;
        _onShare = onShare;
        ShareButton.Visibility = onShare is null ? Visibility.Collapsed : Visibility.Visible;
        UndoButton.Visibility = onUndo is null ? Visibility.Collapsed : Visibility.Visible;
        UndoButton.Click += (_, _) =>
        {
            Close();
            onUndo?.Invoke();
        };
        PreviewKeyDown += (_, e) =>
        {
            if (e.Key == Key.Escape)
            {
                Close();
            }
        };
    }

    private void OnShareClick(object sender, RoutedEventArgs e) => _onShare?.Invoke();

    private void OnCloseClick(object sender, RoutedEventArgs e) => Close();

    private void OnDrag(object sender, MouseButtonEventArgs e) => DragMove();
}

/// <summary>One line in the done dialog: character name, message, and whether it succeeded.</summary>
public sealed record DoneItem(string Label, string Message, bool Ok);
