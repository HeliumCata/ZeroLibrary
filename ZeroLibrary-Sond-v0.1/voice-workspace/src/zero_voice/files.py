"""Strict JSON, package confinement and atomic writes."""

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (
        json.dumps(
            value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
        )
        + "\n"
    ).encode()


def _unique(items):
    result = {}
    for key, value in items:
        require(key not in result, f"duplicate field: {key}")
        result[key] = value
    return result


def parse(raw):
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    encode(value)  # reject surrogates, overflow and non-finite numbers
    return value


def load(path):
    return parse((ROOT / path).read_bytes())


def inside(root, relative):
    path = root / relative
    require(
        not re.match(r"^[a-zA-Z]:", str(relative))
        and not Path(relative).is_absolute()
        and "\\" not in str(relative)
        and ".." not in Path(relative).parts
        and path.resolve().is_relative_to(root.resolve()),
        "path escapes package",
    )
    return path


def atomic(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(handle.name, path)
