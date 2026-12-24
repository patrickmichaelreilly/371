using System.Text.Json;

namespace Chorales.Engine;

public enum Mark { Blank, Wrong, Right, Revealed }

/// <summary>What stands in a blank.</summary>
public sealed record Shown(Mark Mark, Figure? Figure, string? Key);

/// <summary>How many chords have been named, and how many had to be given away.</summary>
public readonly record struct Tally(int Right, int Missed)
{
    public int Answered => Right + Missed;
}

public enum Verdict { Right, TryAgain, Revealed }

/// <summary>Naming the chords of one chorale: two tries at each, then the answer.</summary>
public sealed class Game
{
    private readonly Dictionary<int, bool> results = [];
    private readonly Dictionary<int, int> attempts = [];
    private readonly Shown[] shown;
    private readonly Figure?[] answers;
    private readonly string?[] keyChanges;

    public Game(Chorale chorale)
    {
        Chorale = chorale;
        var events = chorale.Events;
        answers = [.. events.Select(e => Figure.Parse(e.Figure))];
        keyChanges = [.. events.Select((e, i) => i > 0 && events[i - 1].Key != e.Key ? e.Key : null)];
        shown = [.. events.Select(_ => new Shown(Mark.Blank, null, null))];
        Keys = [.. events.Select(e => e.Key).Distinct()];
    }

    public Chorale Chorale { get; }

    public IReadOnlyList<Shown> Blanks => shown;

    /// <summary>Every key the chorale passes through, in order.</summary>
    public IReadOnlyList<string> Keys { get; }

    public int Answered => results.Count;

    public bool Finished => results.Count == shown.Length;

    /// <summary>The key a chord moves to, if it begins a new one.</summary>
    public string? KeyChange(int chord) => keyChanges[chord];

    /// <summary>The next unanswered chord after this one, or the first anywhere, or null when all are done.</summary>
    public int? Next(int after = -1)
    {
        for (var step = 1; step <= shown.Length; step++)
        {
            var i = (after + step) % shown.Length;
            if (!results.ContainsKey(i)) return i;
        }
        return null;
    }

    public Verdict Answer(int chord, Figure figure, string key)
    {
        var tries = attempts[chord] = attempts.GetValueOrDefault(chord) + 1;
        if (Accepts(chord, figure.Canonical, key, tries))
        {
            Settle(chord, true);
            return Verdict.Right;
        }
        if (tries >= 2)
        {
            Settle(chord, false);
            return Verdict.Revealed;
        }
        shown[chord] = new(Mark.Wrong, figure, key == "" ? null : key);
        return Verdict.TryAgain;
    }

    private void Settle(int chord, bool right)
    {
        results[chord] = right;
        shown[chord] = new(right ? Mark.Right : Mark.Revealed, answers[chord], keyChanges[chord]);
    }

    private bool Accepts(int chord, string figure, string key, int tries)
    {
        var accepts = Chorale.Events[chord].Accepts ?? [new(answers[chord]?.Canonical ?? "", null)];
        return accepts.Any(a => a.F == figure && a.K switch
        {
            null => keyChanges[chord] is not { } change || key == change || tries > 1,
            "" => key == "",
            _ => key == a.K,
        });
    }

    private sealed record Saved(Dictionary<int, bool>? R, Dictionary<int, int>? A);

    /// <summary>Progress in the form the app has always kept it, {"r":{"0":true},"a":{"0":1}}, so old progress still opens.</summary>
    public string Save() => JsonSerializer.Serialize(new Saved(results, attempts), JsonSerializerOptions.Web);

    /// <summary>Takes up saved progress. Anything unreadable is ignored.</summary>
    public void Restore(string? saved)
    {
        if (Read(saved) is not { } s) return;
        foreach (var (chord, tries) in s.A ?? []) if (chord >= 0 && chord < shown.Length) attempts[chord] = tries;
        foreach (var (chord, right) in s.R ?? []) if (chord >= 0 && chord < shown.Length) Settle(chord, right);
    }

    public Tally Tally => new(results.Values.Count(right => right), results.Values.Count(right => !right));

    /// <summary>What saved progress comes to, without opening the chorale.</summary>
    public static Tally TallyOf(string? saved) =>
        Read(saved)?.R is { } r ? new(r.Values.Count(right => right), r.Values.Count(right => !right)) : default;

    private static Saved? Read(string? saved)
    {
        if (string.IsNullOrEmpty(saved)) return null;
        try { return JsonSerializer.Deserialize<Saved>(saved, JsonSerializerOptions.Web); }
        catch (JsonException) { return null; }
    }
}
