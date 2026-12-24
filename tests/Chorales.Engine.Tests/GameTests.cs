using Chorales.Engine;

namespace Chorales.Engine.Tests;

public class GameTests
{
    private static Harmony Chord(double at, string key, string figure, params Accept[] accepts) =>
        new(at, 1, 1, key, figure, [60], accepts.Length > 0 ? accepts : null);

    private static Game New(params Harmony[] chords) => new(new(1, "Test", chords, [], ""));

    private static Figure F(string text) => Figure.Parse(text)!;

    [Fact]
    public void A_right_answer_settles_the_blank()
    {
        var game = New(Chord(0, "G", "I"), Chord(1, "G", "V6/5"));
        Assert.Equal(Verdict.Right, game.Answer(1, F("V65"), ""));
        Assert.Equal(Mark.Right, game.Blanks[1].Mark);
        Assert.Equal(1, game.Answered);
        Assert.Equal(0, game.Next(1));
    }

    [Fact]
    public void The_second_wrong_answer_reveals()
    {
        var game = New(Chord(0, "G", "I"));
        Assert.Equal(Verdict.TryAgain, game.Answer(0, F("V"), ""));
        Assert.Equal("V", game.Blanks[0].Figure!.Canonical);
        Assert.Equal(Verdict.Revealed, game.Answer(0, F("IV"), ""));
        Assert.Equal("I", game.Blanks[0].Figure!.Canonical);
        Assert.True(game.Finished);
        Assert.Null(game.Next());
    }

    [Fact]
    public void A_key_change_must_be_entered_at_the_first_try_only()
    {
        Harmony[] chords = [Chord(0, "G", "I"), Chord(1, "D", "V")];
        Assert.Equal(Verdict.Right, New(chords).Answer(1, F("V"), "D"));
        var game = New(chords);
        Assert.Equal("D", game.KeyChange(1));
        Assert.Equal(Verdict.TryAgain, game.Answer(1, F("V"), ""));
        Assert.Equal(Verdict.Right, game.Answer(1, F("V"), ""));
    }

    [Fact]
    public void Other_readings_count_only_with_their_key()
    {
        Harmony[] chords = [Chord(0, "G", "V", new("V", null), new("V/V", ""), new("I", "D"))];
        Assert.Equal(Verdict.Right, New(chords).Answer(0, F("V/V"), ""));
        Assert.Equal(Verdict.TryAgain, New(chords).Answer(0, F("V/V"), "D"));
        Assert.Equal(Verdict.Right, New(chords).Answer(0, F("I"), "D"));
        Assert.Equal(Verdict.TryAgain, New(chords).Answer(0, F("I"), ""));
    }

    [Fact]
    public void Progress_from_the_first_version_of_the_app_opens()
    {
        const string saved = """{"r":{"0":true,"1":false},"a":{"0":1,"1":2,"2":1}}""";
        var game = New(Chord(0, "G", "I"), Chord(1, "G", "V"), Chord(2, "G", "I"));
        game.Restore(saved);
        Assert.Equal([Mark.Right, Mark.Revealed, Mark.Blank], game.Blanks.Select(b => b.Mark));
        Assert.Equal(saved, game.Save());
        Assert.Equal(new Tally(1, 1), Game.TallyOf(saved));
        Assert.Equal(Verdict.Revealed, game.Answer(2, F("V"), ""));   // its first try was used up
    }

    [Theory]
    [InlineData(null)]
    [InlineData("not json")]
    [InlineData("{}")]
    [InlineData("""{"r":{"9":true}}""")]
    public void Unusable_progress_is_ignored(string? saved)
    {
        var game = New(Chord(0, "G", "I"));
        game.Restore(saved);
        Assert.Equal(0, game.Answered);
    }
}
