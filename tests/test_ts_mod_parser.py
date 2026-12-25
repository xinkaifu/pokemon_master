"""Unit tests for the pure-Python Showdown TypeScript declarative parser."""

from __future__ import annotations

from pokemon_master.clean import parse_showdown_ts_table


def test_parse_ts_object_with_methods_regex_and_comments() -> None:
    sample_ts = """
    // Top comment
    export const Items: import('../../../sim/dex-items').ModdedItemDataTable = {
        /* block comment */
        garchompitez: {
            name: "Garchompite Z",
            megaStone: { "Garchomp": "Garchomp-Mega-Z" },
            num: 2600,
            isNonstandard: null,
            onTakeItem(item, source) {
                const re = /garchomp{1,2}/gi;
                if (re.test(source.species.id)) return false;
                return true;
            },
            fling: { basePower: 80 },
        },
        "10000000voltthunderbolt": {
            inherit: true,
            basePower: 195,
            accuracy: true,
            priority: -1,
            onPrepareHit: function(target, source, move) {
                this.attrLastMove('[still]');
            },
        },
    };
    """
    parsed = parse_showdown_ts_table(sample_ts)
    assert set(parsed.keys()) == {"garchompitez", "10000000voltthunderbolt"}
    assert parsed["garchompitez"]["name"] == "Garchompite Z"
    assert parsed["garchompitez"]["megaStone"] == {"Garchomp": "Garchomp-Mega-Z"}
    assert parsed["garchompitez"]["isNonstandard"] is None
    assert parsed["garchompitez"]["fling"] == {"basePower": 80}
    assert "onTakeItem" not in parsed["garchompitez"]

    mv = parsed["10000000voltthunderbolt"]
    assert mv["inherit"] is True
    assert mv["basePower"] == 195
    assert mv["accuracy"] is True
    assert mv["priority"] == -1
    assert "onPrepareHit" not in mv
