# Release Sums

Create a SHA-256 manifest beside release downloads and check the listed
files after copying or downloading them. The manifest uses the familiar
`SHA256SUMS` text format.

Requires Python 3.10 or newer. Run from a checkout.

```sh
python3 release_sums.py build --root dist app.zip 'release notes.txt' > dist/SHA256SUMS
python3 release_sums.py check --root dist dist/SHA256SUMS
```

Paths in the manifest use forward slashes and are relative to `--root`.
Spaces in paths are supported. Paths must use their normalized spelling,
such as `bin/app`. Only files that resolve inside the root are read.

`check -` reads a manifest from standard input. Checksums are generated
in filename order. A missing, unreadable, or changed listed file exits
with status 1. Invalid manifests, missing roots, and generation errors exit
with status 2. Keep an independently trusted copy of the expected manifest
when verifying a download.

Run the tests with `python3 -m unittest discover -s tests -v`.
