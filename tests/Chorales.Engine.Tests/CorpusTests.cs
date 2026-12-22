using System.Text.Json;
using Chorales.Engine;

namespace Chorales.Engine.Tests;

/// <summary>Every packed chorale, as the app opens it.</summary>
public class CorpusTests
{
    private static readonly string Folder = Path.Combine(AppContext.BaseDirectory, "chorales");
    private static readonly List<ChoraleEntry> List = JsonSerializer.Deserialize<List<ChoraleEntry>>(File.ReadAllText(Path.Combine(Folder, "index.json")), JsonSerializerOptions.Web)!;

    [Fact]
    public void Every_chorale_can_be_finished_and_played()
    {
        Assert.Equal(355, List.Count);
        Parallel.ForEach(List, entry =>
        {
            var chorale = Library.Read<Chorale>(File.ReadAllBytes(Path.Combine(Folder, $"{entry.Riem:000}.json.gz")));
            Assert.Equal((entry.Riem, entry.Events), (chorale.Riemenschneider, chorale.Events.Count));
            var game = new Game(chorale);
            for (var i = 0; i < chorale.Events.Count; i++)
            {
                var answer = Figure.Parse(chorale.Events[i].Figure);
                Assert.True(answer is not null, $"{entry.Riem}: cannot read {chorale.Events[i].Figure}");
                Assert.True(game.Answer(i, answer!, game.KeyChange(i) ?? "") == Verdict.Right, $"{entry.Riem} chord {i}: {answer!.Canonical} refused");
            }
            Assert.True(game.Finished);

            var played = Performance.Of(chorale);
            Assert.All(played.Sounds, s => Assert.True(s.Length > 0));
            Assert.All(played.Knots.Zip(played.Knots.Skip(1)), k => Assert.True(k.First.Time < k.Second.Time && k.First.Chord < k.Second.Chord));
        });
    }
}
