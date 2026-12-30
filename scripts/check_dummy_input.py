"""Check the design-stage CSV contract. Only local synthetic fixtures are supported."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def check_dummy(root, relative, policy):
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts or path.suffix != '.csv' or not path.parts or path.parts[0] != 'dummy':
        raise PermissionError("Use a relative CSV path inside dummy/")
    if any(token in part.casefold() for token in policy["forbidden_parts"] for part in path.parts):
        raise PermissionError("Protected path")
    target = root / path
    if any((root / Path(*path.parts[:i])).is_symlink() for i in range(1, len(path.parts)+1)):
        raise PermissionError("Links are outside the dummy contract")
    with target.open(newline='', encoding='utf-8') as stream:
        header = next(csv.reader(stream), [])
    if not header or len(set(header)) != len(header) or not set(header) <= set(policy['allowed_dummy_fields']):
        raise ValueError("Unapproved field")
    return header

def policy():
    return json.loads((ROOT / 'config/input_policy.json').read_text())
