namespace Chorales.Engine;

/// <summary>
/// A note to sound. Times are in performed quarters. Id marks it on the page, if it should be marked. One that only continues a
/// tied note has a Midi of 0: it is marked in its turn, but not struck again.
/// </summary>
public sealed record Sound(int Midi, double Start, double Length, string? Id);

/// <summary>The playhead is at this chord at this time; a fraction is part of the way to the next.</summary>
public sealed record Knot(double Time, double Chord);

/// <summary>What to play and what to show meanwhile. Tempo is left to the player, so that it can change during play.</summary>
public sealed record Performance(IReadOnlyList<Sound> Sounds, IReadOnlyList<Knot> Knots, double End)
{
    /// <summary>How much longer a beat under a fermata is held. Everything after it waits.</summary>
    public const double Hold = 1.7;

    public static Performance Of(Chorale chorale)
    {
        var notes = chorale.Parts.SelectMany(p => p.Notes).Where(n => n is { Midi: not null, Dur: > 0 }).OrderBy(n => n.Offset).ToList();
        var held = Holds(notes);
        double Performed(double at) => at + held.Sum(h => Math.Clamp(at - h.From, 0, h.To - h.From) * (Hold - 1));

        var sounds = notes.Select(n => new Sound(n.Midi!.Value, Performed(n.Offset), Performed(n.Offset + n.Dur) - Performed(n.Offset), null)).ToList();
        return new(sounds, Playhead(chorale.Events, held, Performed), sounds.Select(s => s.Start + s.Length).DefaultIfEmpty(0).Max());
    }

    public static Performance Of(IEnumerable<EngravedNote> notes)
    {
        var heard = notes.Where(n => n.Midi > 0 && n.End > n.Start).OrderBy(n => n.Start).ThenBy(n => n.End).ToList();
        // Verovio gives each note of a tie on its own. The first sounds through to the end of the last.
        var first = new Dictionary<string, string>();
        var until = heard.ToDictionary(n => n.Id, n => n.End);
        foreach (var n in heard)
            if (n.Tied is { } from && until.ContainsKey(from))
                until[first[n.Id] = first.GetValueOrDefault(from, from)] = n.End;
        var sounds = heard.Select(n => first.ContainsKey(n.Id)
            ? new Sound(0, n.Start, n.End - n.Start, n.Id)
            : new Sound(n.Midi, n.Start, until[n.Id] - n.Start, n.Id)).ToList();
        return new(sounds, [], sounds.Select(s => s.Start + s.Length).DefaultIfEmpty(0).Max());
    }

    /// <summary>When a note on the page is struck, or null if it is not one that sounds. For the rest of a tie, that is when the tie began.</summary>
    public double? StruckAt(string id) => Sounds.FirstOrDefault(s => s.Id == id) switch
    {
        null => null,
        { Midi: 0 } rest => Sounds.LastOrDefault(s => s.Midi > 0 && s.Start < rest.Start && s.Start + s.Length >= rest.Start + rest.Length - 1e-6)?.Start ?? rest.Start,
        var struck => struck.Start,
    };

    /// <summary>When a chord is reached.</summary>
    public double TimeOf(int chord) => Knots.First(k => k.Chord == chord).Time;

    /// <summary>The stretches under fermatas, joined where they overlap.</summary>
    private static List<(double From, double To)> Holds(IEnumerable<PartNote> notes)
    {
        var holds = new List<(double From, double To)>();
        foreach (var n in notes.Where(n => n.Fermata).OrderBy(n => n.Offset))
            if (holds.Count > 0 && n.Offset < holds[^1].To)
                holds[^1] = (holds[^1].From, Math.Max(holds[^1].To, n.Offset + n.Dur));
            else
                holds.Add((n.Offset, n.Offset + n.Dur));
        return holds;
    }

    private static List<Knot> Playhead(IReadOnlyList<Harmony> events, List<(double From, double To)> held, Func<double, double> performed)
    {
        var knots = events.Select((e, i) => new Knot(performed(e.Offset), i)).ToList();
        // A hold that starts or ends between two chords changes the playhead's speed there.
        foreach (var at in held.SelectMany(h => new[] { h.From, h.To }))
            for (var i = 0; i + 1 < events.Count; i++)
                if (events[i].Offset < at && at < events[i + 1].Offset)
                    knots.Add(new(performed(at), i + (at - events[i].Offset) / (events[i + 1].Offset - events[i].Offset)));
        return [.. knots.OrderBy(k => k.Time)];
    }
}
