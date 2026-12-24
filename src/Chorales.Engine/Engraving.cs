namespace Chorales.Engine;

/// <summary>Verovio's two spacing values.</summary>
public readonly record struct Spacing(double Linear, double NonLinear)
{
    /// <summary>
    /// The slider, 0 to 100, through three settings checked by eye: tight, medium, wide. Verovio takes no linear value over 1,
    /// and gets no tighter below the tight one than the words allow.
    /// </summary>
    public static Spacing At(double slider)
    {
        var t = Math.Clamp(slider, 0, 100) / 50;
        return t <= 1 ? Between(new(0.25, 0.55), new(0.40, 0.58), t) : Between(new(0.40, 0.58), new(0.90, 0.55), t - 1);
    }

    /// <summary>About how wide the slider makes a chorale, as a multiple of its width at medium: the middle of them all, which differ little.</summary>
    public static double WidthAt(double slider)
    {
        (double At, double Width)[] known = [(0, 0.624), (25, 0.773), (50, 1), (100, 1.891)];
        var t = Math.Clamp(slider, 0, 100);
        var i = 1;
        while (known[i].At < t) i++;
        var (a, b) = (known[i - 1], known[i]);
        return a.Width + (b.Width - a.Width) * (t - a.At) / (b.At - a.At);
    }

    private static Spacing Between(Spacing a, Spacing b, double t) =>
        new(a.Linear + (b.Linear - a.Linear) * t, a.NonLinear + (b.NonLinear - a.NonLinear) * t);
}

/// <summary>A note as engraved: when it sounds, and the left edge of its head in any unit.</summary>
public sealed record EngravedNote(string Id, double Start, double End, int Midi, double X, string? Tied = null);

public static class Onsets
{
    /// <summary>For each chord, the note its blank hangs from: the leftmost of those struck with it. Null if none is.</summary>
    public static string?[] Choose(IReadOnlyList<Harmony> events, IEnumerable<EngravedNote> notes)
    {
        var struck = notes.ToLookup(n => Math.Round(n.Start, 3));
        return [.. events.Select(e => struck[Math.Round(e.Offset, 3)].MinBy(n => n.X)?.Id)];
    }
}

/// <summary>How tall to draw a chorale's staves.</summary>
public static class StaffHeight
{
    /// <summary>Room kept under the staves for the blanks: two rows.</summary>
    private const double Kept = 2 * BlankRows.Pitch + 24;

    /// <param name="window">Height of the window.</param>
    /// <param name="space">Height of the area the score scrolls in.</param>
    public static double For(double window, double space, double zoom) =>
        Math.Max(170, Math.Min(Math.Min(window * 0.46, 300), space - Kept)) * zoom;
}
