"""Generate portable SHA-256 manifests for release files."""

import argparse
from collections.abc import Iterable
import hashlib
from pathlib import Path, PurePosixPath


def relative_name(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if (
        not path.parts or path.is_absolute() or ".." in path.parts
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


def build_manifest(root: Path, names: Iterable[str]) -> str:
    root = root.resolve(strict=True)
    ordered = sorted(names)
    if len(ordered) != len(set(ordered)):
        raise ValueError("duplicate release paths")
    return "\n".join(f"{digest_file(root, name)}  {name}" for name in ordered)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="release-sums", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="write a SHA-256 manifest to standard output")
    build.add_argument("--root", default=Path("."), type=Path)
    build.add_argument("files", nargs="+")
    args = parser.parse_args(argv)

    try:
        manifest = build_manifest(args.root, args.files)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, f"release-sums: {error}\n")
    print(manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
