
"""Load and validate PySentinel's JSON configuration."""

import json
from pathlib import Path

CONFIG_FILE = Path(__file__).with_name("config.json")


def load_config(path=CONFIG_FILE):

    with Path(path).open(
        "r",
        encoding="utf-8"
    ) as config_file:

        config = json.load(config_file)

    required = (
        "disk_path",
        "min_free_percent",
        "folders_to_watch",
        "max_folder_mb",
        "max_file_mb"
    )

    missing = [
        key for key in required
        if key not in config
    ]

    if missing:
        raise ValueError(
            "Missing config setting(s): "
            + ", ".join(missing)
        )

    if not isinstance(config["folders_to_watch"], list):
        raise ValueError(
            "'folders_to_watch' must be a list."
        )

    if not isinstance(config.get("sites", []), list):
        raise ValueError(
            "'sites' must be a list."
        )

    if any(
        not isinstance(site, (str, dict))
        for site in config.get("sites", [])
    ):
        raise ValueError(
            "Each site must be a URL string or an object."
        )

    return config
