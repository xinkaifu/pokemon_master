"""Data ingestion modules."""

from pokemon_master.ingest.showdown_static import (
    POKEAPI_I18N_FILES,
    SHOWDOWN_FILES,
    sync_showdown_raw,
)

__all__ = ["POKEAPI_I18N_FILES", "SHOWDOWN_FILES", "sync_showdown_raw"]
