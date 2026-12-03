#!/usr/bin/env python3
"""Download the pinned inputs and generate the local Maven repository for the SRPM."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
from urllib.parse import urlsplit


def sha256(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(url, digest, destination):
    if urlsplit(url).scheme != "https" or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError(f"Invalid pinned input: {url}")
    if destination.is_file() and sha256(destination) == digest:
        return

    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    try:
        subprocess.run([
            "curl", "--fail", "--location", "--silent", "--show-error",
            "--proto", "=https", "--proto-redir", "=https", "--retry", "3",
            "--connect-timeout", "25", "--max-time", "300", "--output", partial,
            url,
        ], check=True)
        actual = sha256(partial)
        if actual != digest:
            raise ValueError(f"SHA-256 mismatch for {url}: expected {digest}, got {actual}")
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)


def maven_inputs(lockfile, repository, gradle):
    downloads = {}
    for entry in json.loads(lockfile.read_text(encoding="utf-8")):
        directory = PurePosixPath(entry["dest"])
        filename = entry["dest-filename"]
        if entry["type"] != "file" or Path(filename).name != filename or filename in {"", ".."}:
            raise ValueError(f"Invalid Maven input: {entry}")
        if not directory.parts or directory.parts[0] != "gradle" or ".." in directory.parts:
            raise ValueError(f"Invalid Maven directory: {directory}")
        if directory == PurePosixPath("gradle/wrapper"):
            if filename != "gradle-bin.zip" or entry["sha256"] != gradle:
                raise ValueError("Gradle distribution differs from the Maven lock")
            continue
        if directory.parts[1:5] == ("org", "jetbrains", "skiko", "skiko-awt-runtime-linux-arm64"):
            continue

        destination = repository.joinpath(*directory.parts[1:], filename)
        if destination in downloads:
            raise ValueError(f"Duplicate Maven input: {destination.relative_to(repository)}")
        downloads[destination] = (entry["url"], entry["sha256"])
    return downloads


def prepare(spec_path, expanded_spec, directory):
    checksums = {}
    for line in Path(__file__).with_name("sources.sha256").read_text().splitlines():
        digest, filename = line.split()
        checksums[filename] = digest

    tags = dict(re.findall(r"^((?:Source|Patch)\d+):[ \t]+(\S+)[ \t]*$",
                           expanded_spec.read_text(), re.MULTILINE))
    files = {}
    for tag, value in tags.items():
        url = urlsplit(value)
        filename = Path(url.fragment or url.path).name
        files[tag] = directory / filename
        if url.scheme:
            print(f"Fetching {filename}", flush=True)
            download(value.split("#", 1)[0], checksums[filename], files[tag])
        elif tag != "Source3":
            shutil.copyfile(spec_path.parent / filename, files[tag])

    repository = directory / "maven"
    downloads = maven_inputs(files["Source2"], repository, checksums[files["Source1"].name])
    if not downloads:
        raise ValueError("Maven lock is empty")
    print(f"Fetching {len(downloads)} Maven inputs", flush=True)
    with ThreadPoolExecutor(max_workers=12) as executor:
        jobs = [executor.submit(download, url, digest, dest)
                for dest, (url, digest) in downloads.items()]
        try:
            for job in jobs:
                job.result()
        except BaseException:
            for job in jobs:
                job.cancel()
            raise

    subprocess.run([
        "tar", "--sort=name", "--mtime=@0", "--owner=0", "--group=0",
        "--numeric-owner", "--mode=u+rwX,go+rX,go-w", "-I", "zstd -T2 -3",
        "-C", directory, "-cf", files["Source3"], repository.name,
    ], check=True)
    print(f"Prepared {files['Source3'].name}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("expanded_spec", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    prepare(args.spec, args.expanded_spec, args.directory)
