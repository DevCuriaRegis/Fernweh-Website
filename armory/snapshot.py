# SPDX-License-Identifier: MPL-2.0
"""Private transport. A signed file is never a web resource."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import tempfile
import threading

MAX_BYTES = 32 * 1024 * 1024


def secret(path):
    raw = bytes.fromhex(Path(path).read_text("ascii").strip())
    if len(raw) != 32:
        raise ValueError("Use an independent random 32-byte key")
    return raw


def exclusions(path):
    values = set(Path(path).read_text("ascii").split())
    if any(not re.fullmatch("[a-f0-9]{32}", k) for k in values):
        raise ValueError("Invalid exclusion file")
    return values


def domain(version):
    return {1:b"fernweh/tbc/v1\0",2:b"fernweh/public/v2\0"}[version]


def encode(data, key, version=1):
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    tag = hmac.digest(key, domain(version) + body, hashlib.sha256)
    if len(body) + 32 > MAX_BYTES:
        raise ValueError("Snapshot too large")
    return tag + body


def publish(path, data, key, version=1):
    signed = encode(data, key, version)
    verify(signed, key, data["synced"], 300,version)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(signed)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            out.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def verify(raw, key, now, ttl, version=1):
    tag, body = raw[:32], raw[32:]
    if len(raw) > MAX_BYTES or not hmac.compare_digest(tag, hmac.digest(key, domain(version)+body, "sha256")):
        raise ValueError("Invalid snapshot")
    data = json.loads(body)
    if (type(data["version"]) is not int or data["version"] != version or type(data["synced"]) is not int or
            not -10 <= now - data["synced"] < ttl or not isinstance(data["profiles"], dict)):
        raise ValueError("Expired or incompatible snapshot")
    if set(data) != {"version", "synced", "profiles", "trees"}:
        raise ValueError("Unexpected projection fields")
    fields = {"name","role","race","level","guild","gender","faction","health","stats","gear","builds"}
    if version == 2:
        from directory_policy import validate
        validate(data)
        fields.update(("rank","bot","arena","pvp"))
    talents = {role:{str(n["id"]):len(n["ranks"]) for t in trees for n in t["nodes"]}
               for role,trees in data["trees"].items()}
    for k, c in data["profiles"].items():
        if set(c) != fields:
            raise ValueError("Unexpected profile fields")
        if (not re.fullmatch("[a-f0-9]{32}", k) or not c["name"].isalpha() or
                len(c["name"]) > 12 or len(data["trees"][c["role"]]) != 3 or not c["builds"]):
            raise ValueError("Bad profile")
        if not set(c["gear"]) <= {str(i) for i in range(19)}:
            raise ValueError("Unexpected slot")
        if not set(c["stats"]) <= set("maxhealth maxpower1 strength agility stamina intellect spirit armor attackPower spellPower".split()):
            raise ValueError("Unexpected stat")
        allowed = talents[c["role"]]
        for build in c["builds"]:
            if set(build) != {"label","ranks"} or any(type(v) is not int or not 1 <= v <= allowed.get(i,0)
                                                    for i,v in build["ranks"].items()):
                raise ValueError("Unknown talent or rank")
        for item in c["gear"].values():
            if set(item) != {"name","icon","quality","lines"}:
                raise ValueError("Unexpected item field")
    return data


class Cache:
    def __init__(self, path, key, ttl=300, version=1):
        self.version = version
        self.path, self.key, self.ttl = path, key, ttl
        self.lock = threading.Lock()
        self.data = self.stamp = None

    def get(self, now):
        with self.lock:
            try:
                stat = self.path.stat()
                stamp = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
                if stamp != self.stamp:
                    with self.path.open("rb") as f:
                        new = verify(f.read(MAX_BYTES+1), self.key, now, self.ttl,self.version)
                    if self.data and (new["synced"] < self.data["synced"] or
                                      (self.version == 2 and new["synced"] == self.data["synced"] and new != self.data)):
                        raise ValueError("Older snapshot")
                    self.data, self.stamp = new, stamp
                if -10 <= now-self.data["synced"] < self.ttl:
                    return self.data, now-self.data["synced"] > 120
            except (OSError, TypeError, AttributeError, ValueError, KeyError, IndexError):
                if self.data and 0 <= now-self.data["synced"] < self.ttl:
                    return self.data, True
            return None, True
