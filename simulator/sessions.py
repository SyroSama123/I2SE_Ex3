"""Allocate a fresh, numbered results directory without overwriting earlier runs."""
import re

def create_session(root):
    root.mkdir(parents=True, exist_ok=True)
    ids = [int(m.group(1)) for p in root.iterdir()
           if (m := re.fullmatch(r"session_(\d+)", p.name))]
    number = max(ids, default=0) + 1
    while True:
        folder = root / f"session_{number}"
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            number += 1
