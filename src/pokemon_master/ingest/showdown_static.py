"""Static Showdown + Champions Mod + Multilingual Names ingestion and caching."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

SHOWDOWN_REPO = "smogon/pokemon-showdown"
POKEAPI_REPO = "PokeAPI/pokeapi"

SHOWDOWN_FILES: dict[str, str] = {
    "pokedex.ts": "data/pokedex.ts",
    "moves.ts": "data/moves.ts",
    "items.ts": "data/items.ts",
    "abilities.ts": "data/abilities.ts",
    "typechart.ts": "data/typechart.ts",
    "text_moves.ts": "data/text/moves.ts",
    "text_items.ts": "data/text/items.ts",
    "text_abilities.ts": "data/text/abilities.ts",
    "champions_formats_data.ts": "data/mods/champions/formats-data.ts",
    "champions_moves.ts": "data/mods/champions/moves.ts",
    "champions_items.ts": "data/mods/champions/items.ts",
    "champions_abilities.ts": "data/mods/champions/abilities.ts",
    "champions_learnsets.ts": "data/mods/champions/learnsets.ts",
}

POKEAPI_I18N_FILES: dict[str, str] = {
    "pokemon_species_names.csv": "data/v2/csv/pokemon_species_names.csv",
    "move_names.csv": "data/v2/csv/move_names.csv",
    "item_names.csv": "data/v2/csv/item_names.csv",
    "ability_names.csv": "data/v2/csv/ability_names.csv",
}

USER_AGENT = "pokemon-master/0.1 (+https://github.com/xinkaifu/pokemon_master)"


async def _fetch_latest_commit_sha(client: httpx.AsyncClient, repo: str) -> str:
    """Resolve latest default-branch commit SHA on GitHub, falling back to `'master'`."""
    try:
        resp = await client.get(
            f"https://api.github.com/repos/{repo}/commits/master",
            headers={"Accept": "application/vnd.github.v3+json"},
        )
        if resp.status_code == 200:
            sha = resp.json().get("sha")
            if isinstance(sha, str) and len(sha) >= 7:
                return sha
    except httpx.HTTPError:
        pass
    return "master"


async def _download_one(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    key: str,
    url: str,
    dest: Path,
) -> tuple[str, dict[str, str | int]]:
    async with sem:
        resp = await client.get(url)
        resp.raise_for_status()
        content = resp.content
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        sha256 = hashlib.sha256(content).hexdigest()
        return key, {
            "url": url,
            "path": str(dest.name),
            "bytes": len(content),
            "sha256": sha256,
        }


async def sync_showdown_raw_async(
    raw_dir: Path,
    *,
    force: bool = False,
) -> dict:
    """Download Showdown base + `mods/champions` + official Chinese CSVs into `raw_dir`."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = raw_dir / "manifest.json"

    all_expected = list(SHOWDOWN_FILES.keys()) + list(POKEAPI_I18N_FILES.keys())
    if (
        not force
        and manifest_path.exists()
        and all((raw_dir / fname).exists() for fname in all_expected)
    ):
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    sem = asyncio.Semaphore(8)
    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        timeout=httpx.Timeout(30.0),
        follow_redirects=True,
    ) as client:
        showdown_ref = await _fetch_latest_commit_sha(client, SHOWDOWN_REPO)
        tasks = []
        for local_name, remote_path in SHOWDOWN_FILES.items():
            url = f"https://raw.githubusercontent.com/{SHOWDOWN_REPO}/{showdown_ref}/{remote_path}"
            tasks.append(_download_one(client, sem, local_name, url, raw_dir / local_name))
        for local_name, remote_path in POKEAPI_I18N_FILES.items():
            url = f"https://raw.githubusercontent.com/{POKEAPI_REPO}/master/{remote_path}"
            tasks.append(_download_one(client, sem, local_name, url, raw_dir / local_name))

        results = await asyncio.gather(*tasks)

    manifest = {
        "synced_at_utc": datetime.now(UTC).isoformat(),
        "showdown_repo": SHOWDOWN_REPO,
        "showdown_commit": showdown_ref,
        "pokeapi_repo": POKEAPI_REPO,
        "files": dict(results),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def sync_showdown_raw(raw_dir: Path, *, force: bool = False) -> dict:
    """Synchronous wrapper for `sync_showdown_raw_async`."""
    return asyncio.run(sync_showdown_raw_async(raw_dir, force=force))
