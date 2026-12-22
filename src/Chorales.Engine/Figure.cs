using System.Text.RegularExpressions;

namespace Chorales.Engine;

/// <summary>
/// A Roman numeral taken apart. <see cref="Canonical"/> must stay the same as canon_fig() in pipeline/build_chorale.py:
/// both sides reduce a figure to one spelling before comparing.
/// </summary>
/// <param name="Accidental">"b", "#" or "".</param>
/// <param name="Quality">"o", "ø", "+" or "".</param>
/// <param name="Major">Whether the seventh is marked major.</param>
/// <param name="Inversion">The figured-bass digits, top first: "65".</param>
/// <param name="Of">What a secondary chord belongs to, with its slashes: "/V".</param>
public sealed partial record Figure(string Accidental, string Numeral, string Quality, bool Major, string Inversion, string Of)
{
    public string Canonical => Accidental + Numeral + Quality + (Major ? "maj" : "") + Inversion + Of;

    /// <summary>Reads a figure as the analyses write it, or gives null.</summary>
    public static Figure? Parse(string? text)
    {
        var plain = Bracketed().Replace(text ?? "", "").Replace("/o", "ø").Replace("°", "o").Replace("%", "ø");
        if (Shape().Match(plain) is not { Success: true } m) return null;
        var inversion = m.Groups[4].Value.Replace("/", "");
        var major = inversion.StartsWith("maj", StringComparison.Ordinal);
        if (major) inversion = inversion[3..];
        if (inversion == "53") inversion = "";
        return new(m.Groups[1].Value, m.Groups[2].Value, m.Groups[3].Value, major, inversion, m.Groups[5].Value);
    }

    [GeneratedRegex(@"\[[^\]]*\]")]
    private static partial Regex Bracketed();

    [GeneratedRegex(@"^(b|#)?(It|Ger|Fr|N|Cad|VII|VI|IV|III|II|V|I|vii|vi|iv|iii|ii|v|i)(o|°|ø|\+)?((?:maj)?[0-9/]*)((?:/(?:b|#)?(?:VII|VI|IV|III|II|V|I|vii|vi|iv|iii|ii|v|i))*)\z")]
    private static partial Regex Shape();
}
