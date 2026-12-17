# SPDX-License-Identifier: MPL-2.0
"""WSGI entry point for the public edition only. No demo or v1 fallback."""
import os
from pathlib import Path
import sys

root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/"armory"))
from app import public_site

state=Path(os.environ["FERNWEH_PUBLIC_STATE"]).resolve(strict=True)
if state.is_relative_to(root):
    raise ValueError("Private state outside the application is required")
application=public_site(state,proxy=True)
