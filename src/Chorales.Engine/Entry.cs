namespace Chorales.Engine;

/// <summary>What the palette has been set to so far.</summary>
public sealed record Entry
{
    /// <summary>"I" to "VII", or "N", "It", "Ger", "Fr"; null until one is chosen.</summary>
    public string? Numeral { get; init; }

    /// <summary>"M", "m", "o", "%" (half-diminished), "+", or "" for the named chords.</summary>
    public string Quality { get; init; } = "M";

    public string Inversion { get; init; } = "";

    /// <summary>The degree a secondary chord belongs to: "V".</summary>
    public string Of { get; init; } = "";

    /// <summary>The key entered with the chord, or "".</summary>
    public string Key { get; init; } = "";

    public string Accidental { get; init; } = "";

    public bool Major { get; init; }

    public static bool IsNamed(string? numeral) => numeral is "It" or "Ger" or "Fr" or "N";

    /// <summary>The named chords carry their own quality and usual figures. Choosing the same one again clears it.</summary>
    public Entry WithNamed(string numeral) => this with { Numeral = Numeral == numeral ? null : numeral, Quality = "", Inversion = "", Major = false };

    public Figure? Figure => Numeral switch
    {
        null => null,
        "It" => Augmented("6"),
        "Ger" => Augmented("65"),
        "Fr" => Augmented("43"),
        "N" => new("", "N", "", false, Inversion == "6" ? "6" : "", ""),
        _ => new(
            Accidental,
            Quality is "m" or "o" or "%" ? Numeral.ToLowerInvariant() : Numeral,
            Quality switch { "o" => "o", "%" => "ø", "+" => "+", _ => "" },
            Major,
            Major && Inversion == "42" ? "2" : Inversion,
            Of == "" ? "" : "/" + Of),
    };

    private Figure Augmented(string usual) => new("", Numeral!, "", false, Inversion == "" ? usual : Inversion, "");
}
