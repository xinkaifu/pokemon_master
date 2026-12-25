"""Data ingestion modules."""

from pokemon_master.ingest.showdown_static import (
    CORE_WATCH_PATHS,
    POKEAPI_I18N_FILES,
    SHOWDOWN_FILES,
    fetch_upstream_status,
    sync_showdown_raw,
)

__all__ = [
    "CORE_WATCH_PATHS",
    "POKEAPI_I18N_FILES",
    "SHOWDOWN_FILES",
    "fetch_upstream_status",
    "sync_showdown_raw",
]
