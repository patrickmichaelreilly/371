using Chorales.Engine;

namespace Chorales.Engine.Tests;

public class SearchTests
{
    [Theory]
    [InlineData("", true)]
    [InlineData("26", true)]
    [InlineData("67", false)]
    [InlineData("schmucke", true)]
    [InlineData("DICH O", true)]
    [InlineData("liebe  seele", true)]
    [InlineData("jesu", false)]
    public void A_piece_is_found_by_the_start_of_its_number_or_any_of_its_title(string typed, bool fits) =>
        Assert.Equal(fits, Search.Fits(typed, 267, "Schmücke dich, o liebe Seele"));
}
