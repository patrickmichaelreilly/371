using System.Runtime.InteropServices.JavaScript;
using System.Text.Json;
using Chorales.Engine;

namespace Chorales.Web;

/// <summary>The app's calls into score.js: the score on the page, and touches on it.</summary>
public static partial class Page
{
    private const string Module = "Chorales.Score";

    /// <summary>Loads the engraver, which is large.</summary>
    public static async Task LoadAsync()
    {
        await JSHost.ImportAsync(Module, "../js/score.js");
        await Init();
    }

    public static IReadOnlyList<EngravedNote> OpenChorale(string xml, Spacing spacing) => Notes(OpenChorale(xml, spacing.Linear, spacing.NonLinear));

    public static void Respace(Spacing spacing) => Respace(spacing.Linear, spacing.NonLinear);

    public static IReadOnlyList<EngravedNote> OpenSolo(string mei, Spacing spacing, double zoom) => Notes(OpenSolo(mei, spacing.Linear, spacing.NonLinear, zoom));

    public static void Repage(Spacing spacing, double zoom) => Repage(spacing.Linear, spacing.NonLinear, zoom);

    /// <summary>The height of the window, and of the area the score scrolls in.</summary>
    public static (double Window, double Score) Room => Measure() is [var window, var score] ? (window, score) : default;

    private static List<EngravedNote> Notes(string json) => JsonSerializer.Deserialize<List<EngravedNote>>(json, JsonSerializerOptions.Web)!;

    [JSImport("init", Module)]
    private static partial Task Init();

    [JSImport("listen", Module)]
    public static partial void Listen(
        [JSMarshalAs<JSType.Function<JSType.Number>>] Action<int> tapped,
        [JSMarshalAs<JSType.Function<JSType.Number>>] Action<int> pressed,
        [JSMarshalAs<JSType.Function>] Action released,
        [JSMarshalAs<JSType.Function<JSType.String>>] Action<string> noteTapped,
        [JSMarshalAs<JSType.Function<JSType.Number>>] Action<double> zoomed,
        [JSMarshalAs<JSType.Function>] Action resized);

    [JSImport("openChorale", Module)]
    private static partial string OpenChorale(string xml, double linear, double nonLinear);

    /// <summary>Says which note each blank hangs from.</summary>
    [JSImport("align", Module)]
    public static partial void Align(string[] ids);

    [JSImport("respace", Module)]
    private static partial void Respace(double linear, double nonLinear);

    /// <summary>Shows the staff this many times wider than it was drawn, until it is drawn again.</summary>
    [JSImport("widen", Module)]
    public static partial void Widen(double times);

    [JSImport("openSolo", Module)]
    private static partial string OpenSolo(string mei, double linear, double nonLinear, double zoom);

    [JSImport("repage", Module)]
    private static partial void Repage(double linear, double nonLinear, double zoom);

    [JSImport("room", Module)]
    private static partial double[] Measure();

    /// <summary>Sets the height of a chorale's staves and gives the distance along them of each blank's note.</summary>
    [JSImport("setHeight", Module)]
    public static partial double[] SetHeight(double pixels);

    /// <summary>Brings the open piece's line to the middle of the list.</summary>
    [JSImport("showInList", Module)]
    public static partial void ShowInList();

    [JSImport("blankWidths", Module)]
    public static partial double[] BlankWidths();

    /// <summary>Stands the cursor at a chord, or takes it away with -1.</summary>
    [JSImport("point", Module)]
    public static partial void Point(double chord);

    [JSImport("centre", Module)]
    public static partial void Centre(double chord);
}
