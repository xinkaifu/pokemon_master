"""Static Showdown + Champions Mod + Multilingual Names ingestion and caching."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import subprocess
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
    "config_formats.ts": "config/formats.ts",
}

CORE_WATCH_PATHS: tuple[str, ...] = (
    "data/pokedex.ts",
    "data/moves.ts",
    "data/items.ts",
    "data/abilities.ts",
    "data/typechart.ts",
    "data/mods/champions",
    "config/formats.ts",
)

POKEAPI_I18N_FILES: dict[str, str] = {
    "pokemon_species_names.csv": "data/v2/csv/pokemon_species_names.csv",
    "move_names.csv": "data/v2/csv/move_names.csv",
    "move_flavor_text.csv": "data/v2/csv/move_flavor_text.csv",
    "item_names.csv": "data/v2/csv/item_names.csv",
    "item_flavor_text.csv": "data/v2/csv/item_flavor_text.csv",
    "ability_names.csv": "data/v2/csv/ability_names.csv",
    "ability_flavor_text.csv": "data/v2/csv/ability_flavor_text.csv",
}

USER_AGENT = "pokemon-master/0.1 (+https://github.com/xinkaifu/pokemon_master)"


def _get_github_headers() -> dict[str, str]:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github.v3+json",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token and shutil.which("gh"):
        try:
            res = subprocess.run(
                ["gh", "auth", "token"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                token = res.stdout.strip()
        except Exception:
            pass
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


async def _fetch_latest_commit_sha(client: httpx.AsyncClient, repo: str) -> str:
    """Resolve latest default-branch commit SHA on GitHub, falling back to `'master'`."""
    try:
        resp = await client.get(
            f"https://api.github.com/repos/{repo}/commits/master",
            headers=_get_github_headers(),
        )
        if resp.status_code == 200:
            sha = resp.json().get("sha")
            if isinstance(sha, str) and len(sha) >= 7:
                return sha
    except httpx.HTTPError:
        pass
    return "master"


def fetch_upstream_status(baseline_commit: str | None = None) -> dict:
    """Query GitHub for latest Showdown master commit and whether core data paths changed."""
    headers = _get_github_headers()
    with httpx.Client(
        headers=headers, timeout=httpx.Timeout(20.0), follow_redirects=True
    ) as client:
        r_head = client.get(f"https://api.github.com/repos/{SHOWDOWN_REPO}/commits/master")
        r_head.raise_for_status()
        head_data = r_head.json()
        latest_sha = str(head_data["sha"])
        latest_date = str(head_data["commit"]["committer"]["date"])

        changed_core_files: list[str] = []
        commits_between: list[dict[str, str]] = []

        if baseline_commit and baseline_commit != "master" and baseline_commit != latest_sha:
            r_cmp = client.get(
                f"https://api.github.com/repos/{SHOWDOWN_REPO}/compare/{baseline_commit}...{latest_sha}"
            )
            if r_cmp.status_code == 200:
                cmp_data = r_cmp.json()
                for f in cmp_data.get("files", []):
                    fname = str(f.get("filename", ""))
                    if any(fname == p or fname.startswith(f"{p}/") for p in CORE_WATCH_PATHS):
                        changed_core_files.append(fname)
                for c in cmp_data.get("commits", []):
                    msg = str(c.get("commit", {}).get("message", "")).splitlines()[0]
                    commits_between.append(
                        {
                            "sha": str(c.get("sha", ""))[:10],
                            "date": str(c.get("commit", {}).get("committer", {}).get("date", "")),
                            "message": msg,
                        }
                    )
            else:
                # If history is too far apart for compare API, treat as potentially changed
                changed_core_files = list(CORE_WATCH_PATHS)

        return {
            "latest_commit": latest_sha,
            "latest_commit_date": latest_date,
            "baseline_commit": baseline_commit,
            "is_same_commit": baseline_commit == latest_sha,
            "has_core_file_changes": (
                True
                if not baseline_commit or baseline_commit == "master"
                else len(changed_core_files) > 0
            ),
            "changed_core_files": sorted(set(changed_core_files)),
            "commits_between": commits_between,
        }


async def _download_one(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    key: str,
    url: str,
    dest: Path,
    fallback_url: str | None = None,
    fallback_headers: dict[str, str] | None = None,
) -> tuple[str, dict[str, str | int]]:
    async with sem:
        try:
            resp = await client.get(url)
            resp.raise_for_status()
        except (httpx.ConnectError, httpx.RequestError, httpx.HTTPStatusError):
            if fallback_url:
                resp = await client.get(fallback_url, headers=fallback_headers or {})
                resp.raise_for_status()
            else:
                raise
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
    showdown_ref: str | None = None,
) -> dict:
    """Download Showdown base + `mods/champions` + official Chinese CSVs into `raw_dir`."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = raw_dir / "manifest.json"

    all_expected = list(SHOWDOWN_FILES.keys()) + list(POKEAPI_I18N_FILES.keys())
    if (
        not force
        and showdown_ref is None
        and manifest_path.exists()
        and all((raw_dir / fname).exists() for fname in all_expected)
    ):
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    sem = asyncio.Semaphore(8)
    api_headers = dict(_get_github_headers())
    api_headers["Accept"] = "application/vnd.github.v3.raw"

    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        timeout=httpx.Timeout(30.0),
        follow_redirects=True,
    ) as client:
        resolved_ref = showdown_ref or await _fetch_latest_commit_sha(client, SHOWDOWN_REPO)
        tasks = []
        for local_name, remote_path in SHOWDOWN_FILES.items():
            url = f"https://raw.githubusercontent.com/{SHOWDOWN_REPO}/{resolved_ref}/{remote_path}"
            fallback_url = f"https://api.github.com/repos/{SHOWDOWN_REPO}/contents/{remote_path}?ref={resolved_ref}"
            tasks.append(
                _download_one(
                    client,
                    sem,
                    local_name,
                    url,
                    raw_dir / local_name,
                    fallback_url=fallback_url,
                    fallback_headers=api_headers,
                )
            )
        for local_name, remote_path in POKEAPI_I18N_FILES.items():
            # Reuse cached PokeAPI CSVs if present and not forcing full refresh
            local_csv = raw_dir / local_name
            if local_csv.exists() and not force:
                content = local_csv.read_bytes()
                tasks.append(
                    asyncio.sleep(
                        0,
                        result=(
                            local_name,
                            {
                                "url": f"https://raw.githubusercontent.com/{POKEAPI_REPO}/master/{remote_path}",
                                "path": str(local_csv.name),
                                "bytes": len(content),
                                "sha256": hashlib.sha256(content).hexdigest(),
                            },
                        ),
                    )
                )
            else:
                url = f"https://raw.githubusercontent.com/{POKEAPI_REPO}/master/{remote_path}"
                fallback_url = f"https://api.github.com/repos/{POKEAPI_REPO}/contents/{remote_path}?ref=master"
                tasks.append(
                    _download_one(
                        client,
                        sem,
                        local_name,
                        url,
                        local_csv,
                        fallback_url=fallback_url,
                        fallback_headers=api_headers,
                    )
                )

        results = await asyncio.gather(*tasks)

    manifest = {
        "synced_at_utc": datetime.now(UTC).isoformat(),
        "showdown_repo": SHOWDOWN_REPO,
        "showdown_commit": resolved_ref,
        "pokeapi_repo": POKEAPI_REPO,
        "files": dict(results),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def sync_showdown_raw(
    raw_dir: Path,
    *,
    force: bool = False,
    showdown_ref: str | None = None,
) -> dict:
    """Synchronous wrapper for `sync_showdown_raw_async`."""
    return asyncio.run(sync_showdown_raw_async(raw_dir, force=force, showdown_ref=showdown_ref))
