# SPDX-License-Identifier: MPL-2.0
"""Run only in the operator's private realm environment."""
import argparse
import os
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reader import extract
from snapshot import publish, secret

if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    try:
        base = args.config.resolve().parent
        if base.is_relative_to(Path(__file__).resolve().parents[1]):
            raise ValueError("Keep private inputs outside the source tree")
        config = tomllib.loads(args.config.read_text("utf-8"))
        config["dbc"] = base / config["dbc"]
        key = secret(base / "signing.hex")
        password = (base/"reader.secret").read_text("utf-8").rstrip("\r\n")
        data = extract(config, password)
        publish(base/"armory.snapshot", data, key)
        print("Verified projection written.")
    except Exception as e:
        sys.exit(f"Synchronization failed ({type(e).__name__}). Previous snapshot retained.")
