using System.Text.Json;

namespace Chorales.Engine;

/// <summary>One line of the chorale list.</summary>
public sealed record ChoraleEntry(int Riem, string? Title, int Events);

/// <summary>One line of the solo list. The set is "violin" or "cello".</summary>
public sealed record SoloEntry(string Id, int Bwv, int MovementNo, string Movement, string Work, string Set);

/// <summary>A chorale as the pipeline packs it: its score, its notes, and the harmony at each change of chord.</summary>
public sealed record Chorale(int Riemenschneider, string? Title, IReadOnlyList<Harmony> Events, IReadOnlyList<Part> Parts, string Musicxml);

/// <summary>One chord to name. Offset counts quarters from the start, as notated.</summary>
public sealed record Harmony(double Offset, int Measure, double Beat, string Key, string Figure, IReadOnlyList<int> Midi, IReadOnlyList<Accept>? Accepts);

/// <summary>
/// A reading that counts as right. K says what it needs of the key: null, the chord's own key change if it has one;
/// "", no key entered; otherwise that key.
/// </summary>
public sealed record Accept(string F, string? K);

public sealed record Part(string Name, IReadOnlyList<PartNote> Notes);

public sealed record PartNote(double Offset, double Dur, int? Midi, bool Fermata);

/// <summary>A movement from the solo works: a score to read and hear, with nothing to answer.</summary>
public sealed record Solo(string Id, string? Key, string Mei);

/// <summary>Finds pieces in the list.</summary>
public static class Search
{
    /// <summary>Whether a number or title fits what has been typed: a number from its start, a title anywhere, whatever the accents.</summary>
    public static bool Fits(string typed, int number, string? title)
    {
        var sought = Plain(typed);
        return sought == "" || number.ToString().StartsWith(sought, StringComparison.Ordinal) || Plain(title).Contains(sought, StringComparison.Ordinal);
    }

    /// <summary>Letters and digits only, without umlauts, in single-spaced words.</summary>
    private static string Plain(string? text)
    {
        var plain = new System.Text.StringBuilder();
        // Spelled out, because the browser build has no Unicode tables to take accents off with.
        foreach (var c in (text ?? "").ToLowerInvariant())
            if (char.IsLetterOrDigit(c)) plain.Append(c switch { 'ä' => "a", 'ö' => "o", 'ü' => "u", 'é' => "e", 'ß' => "ss", _ => c.ToString() });
            else if (char.IsWhiteSpace(c) && plain.Length > 0 && plain[^1] != ' ') plain.Append(' ');
        return plain.ToString().Trim();
    }
}

/// <summary>Reads the packed files.</summary>
public static class Library
{
    /// <summary>Reads a bundle, whether or not the server or browser has already unzipped it.</summary>
    public static T Read<T>(byte[] bytes)
    {
        using Stream raw = new MemoryStream(bytes);
        using var json = bytes is [0x1f, 0x8b, ..] ? new System.IO.Compression.GZipStream(raw, System.IO.Compression.CompressionMode.Decompress) : raw;
        return JsonSerializer.Deserialize<T>(json, JsonSerializerOptions.Web) ?? throw new JsonException("The file is empty.");
    }

    /// <summary>"G major", "f♯ minor": a key as music21 writes it, in words.</summary>
    public static string KeyName(string? key) =>
        string.IsNullOrEmpty(key) ? "–" : KeySign(key) + (char.IsLower(key[0]) ? " minor" : " major");

    /// <summary>music21 writes a flat as a minus sign.</summary>
    public static string KeySign(string key) => key.Replace('-', '♭');
}
