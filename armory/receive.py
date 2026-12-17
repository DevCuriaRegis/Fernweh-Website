# SPDX-License-Identifier: MPL-2.0
"""Single local receiver. Only a signed v2 file may cross the transfer boundary."""
import argparse
import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from snapshot import MAX_BYTES, exclusions, publish, secret, verify


def receive(source, folder):
    target=folder/"directory.snapshot"
    floor=folder/"minimum.txt"
    if (source.is_symlink() or not source.is_file() or source.resolve().is_relative_to(folder.resolve())
            or folder.resolve().is_relative_to(Path(__file__).resolve().parents[1])):
        raise ValueError("Use separate inbox and state directories outside Git")
    key=secret(folder/"public.hex")
    exclusions(folder/"excluded.txt")
    minimum=int(floor.read_text("ascii").strip())
    with source.open("rb") as stream:
        data=verify(stream.read(MAX_BYTES+1),key,time.time(),120,2)
    if minimum<0 or data["synced"]<=minimum:
        raise ValueError("Duplicate or replay")
    # Storing the floor first closes access briefly if the process is interrupted.
    # Retry with the next successful generation, never roll the floor back.
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as tmp:
        tmp.write(str(data["synced"]).encode("ascii"))
        tmp.flush()
        os.fsync(tmp.fileno())
    try:
        os.replace(tmp.name,floor)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    publish(target,data,key,version=2)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("incoming",type=Path)
    parser.add_argument("state",type=Path)
    args=parser.parse_args()
    os.umask(0o077)
    try:
        receive(args.incoming,args.state)
    except Exception as exc:
        sys.exit("Directory import rejected ("+type(exc).__name__+").")
    print("Directory imported.")
