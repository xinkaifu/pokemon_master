"""Unit tests for Showdown Champions semantic diff engine and morning report renderer."""

from __future__ import annotations

from pokemon_master.clean import (
    compute_champions_diff,
    extract_champions_vgc_formats,
    render_morning_report_md,
)


def _sample_tables(commit: str, *, move_bp: int = 100, legal_species_extra: bool = False) -> dict:
    species = [
        {
            "species_id": "garchompmegaz",
            "name_zh": "超级烈咬陆鲨Z",
            "name_en": "Garchomp-Mega-Z",
            "type1": "Dragon",
            "type2": None,
            "hp": 108,
            "atk": 130,
            "def": 85,
            "spa": 141,
            "spd": 85,
            "spe": 151,
            "ability_0_id": "levitate",
            "ability_1_id": None,
            "ability_h_id": None,
            "required_item_id": "garchompitez",
            "weight_kg": 99.0,
            "doubles_tier": "DOU",
            "is_champions_legal": True,
        }
    ]
    if legal_species_extra:
        species.append(
            {
                "species_id": "fluttermane",
                "name_zh": "振翼发",
                "name_en": "Flutter Mane",
                "type1": "Ghost",
                "type2": "Fairy",
                "hp": 55,
                "atk": 55,
                "def": 55,
                "spa": 135,
                "spd": 135,
                "spe": 135,
                "ability_0_id": "protosynthesis",
                "ability_1_id": None,
                "ability_h_id": None,
                "required_item_id": None,
                "weight_kg": 4.0,
                "doubles_tier": "DOU",
                "is_champions_legal": True,
            }
        )
    moves = [
        {
            "move_id": "firstimpression",
            "name_zh": "迎头一击",
            "name_en": "First Impression",
            "type": "Bug",
            "category": "Physical",
            "base_power": move_bp,
            "accuracy": 100,
            "always_hits": False,
            "champions_pp": 12,
            "priority": 2,
            "target": "normal",
            "is_champions_legal": True,
        }
    ]
    return {
        "sync_metadata": [{"showdown_commit": commit}],
        "species": species,
        "moves": moves,
        "items": [],
        "abilities": [],
        "learnsets": [{"species_id": "garchompmegaz", "move_id": "firstimpression"}],
    }


def test_compute_diff_and_render_morning_report() -> None:
    old_t = _sample_tables("aaaa11112222", move_bp=90, legal_species_extra=False)
    new_t = _sample_tables("bbbb33334444", move_bp=100, legal_species_extra=True)

    diff = compute_champions_diff(
        old_t,
        new_t,
        old_formats=[
            {
                "name": "[Gen 9 Champions] VGC 2026 Reg M-C",
                "mod": "champions",
                "ruleset": "",
                "banlist": "",
            }
        ],
        new_formats=[
            {
                "name": "[Gen 9 Champions] VGC 2026 Reg M-D",
                "mod": "champions",
                "ruleset": "",
                "banlist": "",
            }
        ],
        changed_core_files=["data/mods/champions/moves.ts", "config/formats.ts"],
    )

    assert diff.has_semantic_changes is True
    assert len(diff.formats_added) == 1
    assert len(diff.formats_removed) == 1
    assert len(diff.species_added) == 1
    assert diff.species_added[0]["species_id"] == "fluttermane"
    assert len(diff.moves_modified) == 1
    assert diff.moves_modified[0]["changes"]["base_power"] == {"old": 90, "new": 100}

    md = render_morning_report_md(diff, report_date="2026-12-26")
    assert "Pokémon Champions 早报" in md
    assert "VGC 2026 Reg M-D" in md
    assert "振翼发" in md
    assert "`base_power`: `90` -> `100`" in md


def test_extract_champions_vgc_formats() -> None:
    sample_ts = """
	{
		name: "[Gen 9 Champions] VGC 2026 Reg M-D",
		mod: 'champions',
		gameType: 'doubles',
		ruleset: ['Flat Rules', 'VGC Timer', 'Open Team Sheets'],
	},
	{
		name: "[Gen 9 Champions] VGC 2026 Reg M-D (Bo3)",
		mod: 'champions',
		gameType: 'doubles',
		ruleset: ['Flat Rules', 'VGC Timer', 'Force Open Team Sheets', 'Best of = 3'],
	},
    """
    fmts = extract_champions_vgc_formats(sample_ts)
    assert [f["name"] for f in fmts] == [
        "[Gen 9 Champions] VGC 2026 Reg M-D",
        "[Gen 9 Champions] VGC 2026 Reg M-D (Bo3)",
    ]
