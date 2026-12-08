"""Generate and verify SHA-256 manifests for release files."""

import argparse
from collections.abc import Iterable
import hashlib
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sys


CHECKSUM_LINE = re.compile(r"([0-9a-fA-F]{64}) [ *](.+)")


def relative_name(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if (
        not path.parts or path.is_absolute() or PureWindowsPath(name).drive or ".." in path.parts
        or path.as_posix() != name or "\\" in name
        or not all(char.isprintable() for char in name)
    ):
        raise ValueError(f"expected a clean relative release path: {name!r}")
    return path


def digest_file(root: Path, name: str) -> str:
    relative = relative_name(name)
    target = root.joinpath(*relative.parts).resolve(strict=True)
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError(f"expected a regular file inside the root: {name!r}")
    digest = hashlib.sha256()
    with target.open("rb") as source:
        for block in iter(lambda: source.read(128 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def resolve_root(root: Path) -> Path:
    resolved = root.resolve(strict=True)
    if not resolved.is_dir():
        raise ValueError(f"expected a directory for --root: {root}")
    return resolved


def build_manifest(root: Path, names: Iterable[str]) -> str:
    root = resolve_root(root)
    ordered = sorted(names)
    if len(ordered) != len(set(ordered)):
        raise ValueError("duplicate release paths")
    return "\n".join(f"{digest_file(root, name)}  {name}" for name in ordered)


def read_manifest(lines: Iterable[str]) -> dict[str, str]:
    checksums = {}
    for number, raw_line in enumerate(lines, 1):
        line = raw_line.rstrip("\r\n")
        if not line:
            continue
        match = CHECKSUM_LINE.fullmatch(line)
        if match is None:
            raise ValueError(f"line {number}: expected a SHA-256 digest and a file name")
        digest, name = match.groups()
        relative_name(name)
        if name in checksums:
            raise ValueError(f"line {number}: duplicate release path {name!r}")
        checksums[name] = digest.lower()
    if not checksums:
        raise ValueError("the manifest contains no checksums")
    return checksums


def verify_manifest(root: Path, checksums: dict[str, str]) -> list[str]:
    root = resolve_root(root)
    errors = []
    for name, expected in checksums.items():
        try:
            actual = digest_file(root, name)
        except (OSError, ValueError, RuntimeError) as error:
            errors.append(f"{name!r}: {error}")
            continue
        if actual != expected:
            errors.append(f"{name!r}: SHA-256 mismatch")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="release-sums", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="write a SHA-256 manifest to standard output")
    build.add_argument("--root", default=Path("."), type=Path)
    build.add_argument("files", nargs="+")
    check = commands.add_parser("check", help="verify the files listed in a SHA-256 manifest")
    check.add_argument("--root", default=Path("."), type=Path)
    check.add_argument("manifest", help="manifest file or - for standard input")
    args = parser.parse_args(argv)

    try:
        if args.command == "build":
            print(build_manifest(args.root, args.files))
            return 0
        if args.manifest == "-":
            checksums = read_manifest(line.decode("utf-8") for line in sys.stdin.buffer)
        else:
            with Path(args.manifest).open(encoding="utf-8") as lines:
                checksums = read_manifest(lines)
        errors = verify_manifest(args.root, checksums)
    except UnicodeError:
        parser.exit(2, "release-sums: expected a UTF-8 manifest\n")
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, f"release-sums: {error}\n")
    if errors:
        for error in errors:
            print(f"release-sums: {error}", file=sys.stderr)
        return 1
    print(f"Verified {len(checksums)} file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
