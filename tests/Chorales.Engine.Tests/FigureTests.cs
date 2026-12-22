using Chorales.Engine;

namespace Chorales.Engine.Tests;

public class FigureTests
{
    [Theory]
    [InlineData("I", "I")]
    [InlineData("V6/5", "V65")]
    [InlineData("V6/5/V/III", "V65/V/III")]
    [InlineData("I5/3", "I")]
    [InlineData("vii/o7", "viiø7")]
    [InlineData("vii%7", "viiø7")]
    [InlineData("vii°6", "viio6")]
    [InlineData("IVmaj7", "IVmaj7")]
    [InlineData("bVII6", "bVII6")]
    [InlineData("Ger6/5", "Ger65")]
    [InlineData("V7[no5]", "V7")]
    public void Figures_reduce_to_one_spelling(string written, string canonical) => Assert.Equal(canonical, Figure.Parse(written)?.Canonical);

    [Theory]
    [InlineData("")]
    [InlineData(null)]
    [InlineData("X7")]
    [InlineData("I\n")]
    public void What_is_not_a_figure_is_refused(string? written) => Assert.Null(Figure.Parse(written));

    [Fact]
    public void The_palette_spells_what_is_chosen()
    {
        Assert.Null(new Entry().Figure);
        Assert.Equal("V65/V", new Entry { Numeral = "V", Inversion = "65", Of = "V" }.Figure!.Canonical);
        Assert.Equal("viiø7", new Entry { Numeral = "VII", Quality = "%", Inversion = "7" }.Figure!.Canonical);
        Assert.Equal("bII6", new Entry { Numeral = "II", Accidental = "b", Inversion = "6" }.Figure!.Canonical);
        Assert.Equal("IVmaj2", new Entry { Numeral = "IV", Major = true, Inversion = "42" }.Figure!.Canonical);
    }

    [Fact]
    public void Named_chords_bring_their_usual_figures()
    {
        var entry = new Entry { Numeral = "V", Inversion = "7" };
        Assert.Equal("Ger65", entry.WithNamed("Ger").Figure!.Canonical);
        Assert.Equal("It6", entry.WithNamed("It").Figure!.Canonical);
        Assert.Equal("N6", (entry.WithNamed("N") with { Inversion = "6" }).Figure!.Canonical);
        Assert.Null(entry.WithNamed("N").WithNamed("N").Figure);
    }
}
