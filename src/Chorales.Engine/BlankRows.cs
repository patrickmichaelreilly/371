namespace Chorales.Engine;

/// <summary>Where a blank stands: how many rows down, and how far its middle is to the right of its note.</summary>
public readonly record struct Place(int Row, double Shift);

/// <summary>
/// Sets blanks under their notes. Where notes are too close for blanks side by side, some drop to lower rows, each joined to its
/// note by a line that runs down past the rows above without crossing a blank.
/// </summary>
public static class BlankRows
{
    /// <summary>Distance from one row to the next, in pixels.</summary>
    public const double Pitch = 46;

    private const int Rows = 4, Beam = 24;
    private const float Gap = 3, LineGap = 2, Tail = 5, Far = -1e6f;

    /// <summary>One arrangement so far. The rooms say, for each row, the furthest left that the next blank may start and the next line may fall.</summary>
    private struct State
    {
        public float Cost;
        public Rooms Blank, Line;
        public int Before;
        public Place Place;
    }

    [System.Runtime.CompilerServices.InlineArray(Rows)]
    private struct Rooms { private float first; }

    /// <param name="notes">The middle of each note, left to right.</param>
    /// <param name="widths">The width of each blank with what stands in it.</param>
    public static Place[] Arrange(IReadOnlyList<double> notes, IReadOnlyList<double> widths)
    {
        // A beam search: keep the best few arrangements after each blank.
        var steps = new State[notes.Count][];
        State start = default;
        for (var row = 0; row < Rows; row++) start.Blank[row] = start.Line[row] = Far;
        State[] states = [start];
        var next = new List<State>(Beam * Rows * 3);
        for (var i = 0; i < notes.Count; i++)
        {
            float x = (float)notes[i], half = (float)widths[i] / 2, reach = Math.Max(0, half - Tail);
            next.Clear();
            for (var from = 0; from < states.Length; from++)
                for (var row = 0; row < Rows; row++)
                {
                    // Under its note, only as far right as it must go, or well left to leave room for the next.
                    var pushed = Math.Clamp(states[from].Blank[row] - (x - half), 0, reach);
                    Add(next, states[from], from, row, pushed, x, half);
                    if (pushed == 0) Add(next, states[from], from, row, -reach, x, half);
                    if (pushed == 0) Add(next, states[from], from, row, -reach / 2, x, half);
                }
            next.Sort((a, b) => a.Cost.CompareTo(b.Cost));
            steps[i] = states = Best(next, x);
        }
        var places = new Place[notes.Count];
        for (int i = notes.Count - 1, at = 0; i >= 0; i--)
        {
            places[i] = steps[i][at].Place;
            at = steps[i][at].Before;
        }
        return places;
    }

    private static void Add(List<State> next, in State state, int from, int row, float shift, float x, float half)
    {
        float left = x + shift - half, right = x + shift + half;
        var clash = Math.Max(0, state.Blank[row] - left);
        for (var above = 0; above < row; above++) clash += Math.Max(0, state.Line[above] - x);
        var put = state;
        put.Before = from;
        put.Place = new(row, shift);
        // Two rows always show, so moving aside is better than going to a third; overlapping is worse than anything.
        put.Cost += row * row + Math.Abs(shift) / 12 + (clash > 0 ? 30 + clash * 5 : 0);
        put.Blank[row] = Math.Max(put.Blank[row], right + Gap);
        put.Line[row] = Math.Max(put.Line[row], right + LineGap);
        for (var above = 0; above < row; above++) put.Blank[above] = Math.Max(put.Blank[above], x + LineGap);
        next.Add(put);
    }

    /// <summary>The cheapest few, leaving out any that cost more than another and leave no more room.</summary>
    private static State[] Best(List<State> sorted, float x)
    {
        var kept = new List<State>(Beam);
        foreach (var s in sorted)
        {
            var beaten = false;
            foreach (var k in kept)
            {
                beaten = true;
                for (var row = 0; row < Rows && beaten; row++)
                    beaten = Math.Max(k.Blank[row], x) <= Math.Max(s.Blank[row], x) && Math.Max(k.Line[row], x) <= Math.Max(s.Line[row], x);
                if (beaten) break;
            }
            if (!beaten) kept.Add(s);
            if (kept.Count == Beam) break;
        }
        return [.. kept];
    }
}
