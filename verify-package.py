#!/usr/bin/env python3
"""Check the staged jpackage layout, class paths and native renderer checksum."""

import argparse
import hashlib
from pathlib import Path
import stat
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile


MAIN_CLASSES = {
    "ABDownloadManager": "com.abdownloadmanager.desktop.AppKt",
    "ABDownloadManagerCli": "com.abdownloadmanager.desktop.cli.CliAppKt",
    "ABDownloadManagerNativeMessagingHost": (
        "com.abdownloadmanager.desktop.nativemessaging.host.NativeMessagingHostKt"
    ),
}


def manifest_attributes(data):
    """Unfold continuation lines and read only the manifest's main section."""
    logical = []
    for line in data.decode("utf-8").splitlines():
        if not line:
            break
        if line.startswith(" "):
            if not logical:
                raise ValueError("manifest starts with a continuation line")
            logical[-1] += line[1:]
        else:
            logical.append(line)
    return dict(line.split(": ", 1) for line in logical)


def verify(app, annotations):
    app = app.resolve()
    jars = app / "lib/app"
    pathing = jars / "pathing-classpath.jar"
    with ZipFile(pathing) as archive:
        attributes = manifest_attributes(archive.read("META-INF/MANIFEST.MF"))
    entries = attributes["Class-Path"].split()
    if not entries:
        raise ValueError("the application's manifest has an empty Class-Path")

    class_files = set()
    shared_annotations = []
    for entry in entries:
        url = urlsplit(entry)
        if url.scheme or url.netloc or url.query or url.fragment:
            raise ValueError(f"non-local Class-Path entry: {entry}")
        target = jars / unquote(url.path, errors="strict")
        if target.parent != jars or not target.is_file():
            raise ValueError(f"invalid Class-Path entry: {entry}")
        if target.name.startswith("annotations-"):
            if not target.is_symlink() or target.readlink() != annotations:
                raise ValueError(f"expected Fedora's annotations JAR at {target}")
            shared_annotations.append(target)
        elif not target.resolve().is_relative_to(jars):
            raise ValueError(f"escaping Class-Path entry: {entry}")
        with ZipFile(target) as archive:
            class_files.update(archive.namelist())
    if len(shared_annotations) != 1:
        raise ValueError("Class-Path must list the system annotations JAR once")

    primary = app / "bin/ABDownloadManager"
    native_files = []
    for launcher, main_class in MAIN_CLASSES.items():
        executable = app / "bin" / launcher
        if not executable.samefile(primary):
            raise ValueError(f"launcher is not hardlinked: {launcher}")
        config = (jars / (launcher + ".cfg")).read_text(encoding="utf-8")
        if "app.classpath=$APPDIR/pathing-classpath.jar" not in config.splitlines():
            raise ValueError(f"unexpected Class-Path in {launcher}.cfg")
        if f"app.mainclass={main_class}" not in config.splitlines():
            raise ValueError(f"wrong main class in {launcher}.cfg")
        if main_class.replace(".", "/") + ".class" not in class_files:
            raise ValueError(f"missing main class: {main_class}")
        native_files.append(executable)

    skiko = jars / "libskiko-linux-x64.so"
    native_files.extend((app / "lib/libapplauncher.so", skiko))
    for native in native_files:
        if stat.S_IMODE(native.stat().st_mode) != 0o755:
            raise ValueError(f"unexpected native file permissions: {native}")

    expected_hash = skiko.with_suffix(skiko.suffix + ".sha256").read_text().strip()
    actual_hash = hashlib.sha256(skiko.read_bytes()).hexdigest()
    if expected_hash != actual_hash:
        raise ValueError("Skiko's SHA-256 sidecar does not match the processed ELF")
    print(f"Verified {len(entries)} Class-Path entries and all three main classes")
    print("Verified three hardlinked launchers and Skiko's SHA-256")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("annotations", type=Path)
    args = parser.parse_args()
    verify(args.app, args.annotations)


if __name__ == "__main__":
    main()
