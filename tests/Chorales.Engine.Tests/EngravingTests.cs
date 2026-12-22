using Chorales.Engine;

namespace Chorales.Engine.Tests;

public class EngravingTests
{
    [Fact]
    public void The_slider_passes_through_its_three_settings_and_always_widens()
    {
        Assert.Equal(new(0.25, 0.55), Spacing.At(0));
        Assert.Equal(new(0.40, 0.58), Spacing.At(50));
        Assert.Equal(0.90, Spacing.At(100).Linear, 9);
        for (var i = 1; i <= 100; i++) Assert.True(Spacing.At(i).Linear > Spacing.At(i - 1).Linear);
        Assert.Equal(Spacing.At(100), Spacing.At(500));
    }

    [Fact]
    public void The_expected_width_grows_with_the_slider_and_is_one_at_medium()
    {
        Assert.Equal(1, Spacing.WidthAt(50), 9);
        Assert.Equal(1.891, Spacing.WidthAt(100), 9);
        for (var i = 1; i <= 100; i++) Assert.True(Spacing.WidthAt(i) > Spacing.WidthAt(i - 1));
    }

    [Fact]
    public void A_blank_hangs_from_the_leftmost_note_struck_with_its_chord()
    {
        Harmony Chord(double at) => new(at, 1, 1, "C", "I", [], null);
        EngravedNote[] notes = [new("a", 0, 2, 60, 5), new("b", 0, 1, 48, 4), new("c", 1.0001, 2, 50, 9)];
        Assert.Equal(new string?[] { "b", "c", null }, Onsets.Choose([Chord(0), Chord(1), Chord(1.5)], notes));
    }

    [Theory]
    [InlineData(844, 522, 300)]   // a tall phone: as it always was
    [InlineData(667, 344, 228)]   // a short one: smaller, so that two rows of blanks show
    [InlineData(400, 100, 170)]   // no smaller than this; the score scrolls
    public void The_staff_leaves_room_for_the_blanks(double window, double space, double height) =>
        Assert.Equal(height, StaffHeight.For(window, space, 1), 9);

    [Fact]
    public void Roomy_blanks_stay_in_one_row_under_their_notes() =>
        Assert.All(BlankRows.Arrange([0, 60, 120, 180], [34, 34, 50, 34]), p => Assert.Equal(new Place(0, 0), p));

    [Fact]
    public void Crowded_blanks_take_turns_between_two_rows()
    {
        var rows = BlankRows.Arrange([.. Enumerable.Range(0, 8).Select(i => i * 24.0)], [.. Enumerable.Repeat(34.0, 8)]).Select(p => p.Row).ToArray();
        Assert.All(Enumerable.Range(1, 7), i => Assert.NotEqual(rows[i], rows[i - 1]));
        Assert.Equal(1, rows.Max());
    }

    /// <summary>Random runs of close notes with a mix of blanks and answers: nothing overlaps and no line crosses a blank.</summary>
    [Fact]
    public void Blanks_never_overlap_and_lines_never_cross_them()
    {
        var random = new Random(371);
        for (var run = 0; run < 60; run++)
        {
            var notes = new double[50];
            for (var i = 1; i < 50; i++) notes[i] = notes[i - 1] + 17 + random.NextDouble() * 30;
            double[] widths = [.. notes.Select(_ => random.Next(4) == 0 ? 56.0 : 34.0)];
            Assert.Empty(Clashes(notes, widths, BlankRows.Arrange(notes, widths)));
        }
    }

    private static IEnumerable<string> Clashes(double[] notes, double[] widths, Place[] places)
    {
        double Left(int i) => notes[i] + places[i].Shift - widths[i] / 2;
        double Right(int i) => Left(i) + widths[i];
        for (var i = 0; i < notes.Length; i++)
            for (var j = Math.Max(0, i - 8); j < Math.Min(notes.Length, i + 9); j++)
            {
                if (i == j) continue;
                if (places[i].Row == places[j].Row && Left(i) < Right(j) && Left(j) < Right(i)) yield return $"{i} overlaps {j}";
                if (places[i].Row > places[j].Row && notes[i] > Left(j) && notes[i] < Right(j)) yield return $"the line of {i} crosses {j}";
            }
    }
}
