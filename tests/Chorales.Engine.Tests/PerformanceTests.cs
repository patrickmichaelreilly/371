using Chorales.Engine;

namespace Chorales.Engine.Tests;

public class PerformanceTests
{
    private static Chorale With(double[] chords, params PartNote[] notes) =>
        new(1, "", [.. chords.Select(at => new Harmony(at, 1, 1, "C", "I", [], null))], [new("S", notes)], "");

    [Fact]
    public void A_fermata_holds_its_beat_and_delays_the_rest()
    {
        var p = Performance.Of(With([0, 1, 2], new(0, 1, 60, false), new(1, 1, 62, true), new(2, 1, 64, false)));
        Assert.Equal([0, 1, 2.7], p.Sounds.Select(s => s.Start), Close);
        Assert.Equal([1, 1.7, 1], p.Sounds.Select(s => s.Length), Close);
        Assert.Equal(3.7, p.End, 9);
        Assert.Equal(2.7, p.TimeOf(2), 9);
    }

    [Fact]
    public void The_playhead_slows_inside_a_hold_between_chords()
    {
        var p = Performance.Of(With([0, 4], new(0, 2, 60, false), new(2, 1, 62, true), new(3, 1, 64, false)));
        Assert.Equal([0, 2, 3.7, 4.7], p.Knots.Select(k => k.Time), Close);
        Assert.Equal([0, 0.5, 0.75, 1], p.Knots.Select(k => k.Chord), Close);
    }

    [Fact]
    public void Overlapping_fermatas_are_one_hold()
    {
        var p = Performance.Of(With([0], new(0, 2, 60, true), new(0, 1, 48, true), new(1, 1, 50, true)));
        Assert.Equal(3.4, p.End, 9);
    }

    [Fact]
    public void Engraved_notes_keep_their_ids_and_silent_ones_are_left_out()
    {
        var p = Performance.Of([new("b", 1, 2, 62, 0), new("a", 0, 1, 60, 0), new("grace", 1, 1, 61, 0), new("rest", 0, 1, 0, 0)]);
        Assert.Equal(["a", "b"], p.Sounds.Select(s => s.Id));
    }

    [Fact]
    public void A_tied_note_is_struck_once_and_sounds_to_the_end_of_the_tie()
    {
        var p = Performance.Of([new("a", 0, 1, 60, 0), new("b", 1, 2, 60, 0, "a"), new("c", 2, 4, 60, 0, "b"), new("low", 1, 2, 48, 0)]);
        var struck = p.Sounds.Where(s => s.Midi > 0).ToList();
        Assert.Equal([("a", 0.0, 4.0), ("low", 1.0, 1.0)], struck.Select(s => (s.Id!, s.Start, s.Length)));
        Assert.Equal(["b", "c"], p.Sounds.Where(s => s.Midi == 0).Select(s => s.Id));   // still marked in turn
        Assert.Equal(0, p.StruckAt("c"));
        Assert.Equal(1, p.StruckAt("low"));
        Assert.Null(p.StruckAt("rest"));
    }

    private static bool Close(double a, double b) => Math.Abs(a - b) < 1e-9;
}
