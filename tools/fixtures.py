"""Create or verify an isolated transfer fixture, without using personal files."""
import argparse
import hashlib
from pathlib import Path
import sys

MIB = 1024 * 1024
BATCH = (
    ("空文件.txt", 0),
    ("中文 与空格 🌏.txt", 175),
    ("跨块边界.bin", 256 * 1024 + 1),
    ("同名.txt", 601),
    ("大文件 1GiB.bin", 1024 * MIB),
)
EXISTING = "预先保存的文件，请勿覆盖。\n".encode("utf-8")


def content(name, size):
    if name.endswith(".txt"):
        line = ("EasyLink transfer test " + name + "\n").encode("utf-8")
        yield line[:size].ljust(size, b" ")
        return
    # Deterministic synthetic binary blocks. Stream instead of allocating 1 GiB.
    seed = hashlib.sha256(("EasyLink/" + name).encode()).digest()
    pattern = seed * (MIB // len(seed))
    for i in range(0, size, MIB):
        yield pattern[:min(MIB, size - i)]


def fixture(root, repeat, large, write):
    if write:
        root.mkdir(parents=True, exist_ok=False)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Use a dedicated test directory")
    expected = {name for name, _ in BATCH if large or not name.endswith("1GiB.bin")}
    if repeat:
        expected.add("同名 (1).txt")
    if write and repeat:
        with (root / "同名.txt").open("xb") as f:
            f.write(EXISTING)
        return
    if not write:
        if {p.name for p in root.iterdir() if p.name != ".DS_Store"} != expected:
            raise ValueError("Unexpected names or file count. Use a fresh test directory for each batch.")
        if repeat:
            old = root / "同名.txt"
            if old.is_symlink() or not old.is_file() or old.stat().st_size != len(EXISTING) or old.read_bytes() != EXISTING:
                raise ValueError("Original same-name file changed")
    for name, size in BATCH:
        if name not in expected:
            continue
        path = root / ("同名 (1).txt" if repeat and name == "同名.txt" else name)
        digest = hashlib.sha256()
        total = 0
        if write:
            with path.open("xb") as output:
                for block in content(name, size):
                    output.write(block)
                    digest.update(block)
                    total += len(block)
        else:
            if path.is_symlink() or not path.is_file():
                raise ValueError("Expected a regular file")
            for block in content(name, size):
                digest.update(block)
                total += len(block)
            with path.open("rb") as f:
                if path.stat().st_size != total or hashlib.file_digest(f, "sha256").digest() != digest.digest():
                    raise ValueError(f"Size or SHA-256 mismatch: {path.name}")
        print(digest.hexdigest(), total, path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "seed", "verify"])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--small", action="store_true", help="omit 1 GiB file in smoke tests")
    parser.add_argument("--duplicate", action="store_true", help="verify a previously seeded destination")
    args = parser.parse_args()
    if args.duplicate and args.action != "verify":
        parser.error("--duplicate is only used during verification")
    try:
        fixture(args.directory, args.action == "seed" or args.duplicate, not args.small, args.action != "verify")
    except (ValueError, OSError) as error:
        sys.exit(f"FAIL: {error}")
