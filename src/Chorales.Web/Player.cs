using System.Runtime.InteropServices.JavaScript;
using System.Text.Json;
using Chorales.Engine;

namespace Chorales.Web;

/// <summary>The app's calls into player.js: sound.</summary>
public static partial class Player
{
    private const string Module = "Chorales.Player";

    public static async Task LoadAsync()
    {
        await JSHost.ImportAsync(Module, "../js/player.js");
        Init();
    }

    /// <summary>Plays from a time in performed quarters. <paramref name="ended"/> runs when it reaches the end, not when it is stopped.</summary>
    public static void Play(Performance performance, double from, double tempo, Action ended) =>
        Play(JsonSerializer.Serialize(performance, JsonSerializerOptions.Web), from, tempo, ended);

    [JSImport("init", Module)]
    private static partial void Init();

    [JSImport("play", Module)]
    private static partial void Play(string performance, double from, double tempo, [JSMarshalAs<JSType.Function>] Action ended);

    [JSImport("stop", Module)]
    public static partial void Stop();

    [JSImport("setTempo", Module)]
    public static partial void SetTempo(double tempo);

    /// <summary>Sounds a chord until <see cref="StopChord"/>.</summary>
    [JSImport("startChord", Module)]
    public static partial void StartChord(int[] pitches);

    [JSImport("stopChord", Module)]
    public static partial void StopChord();
}
