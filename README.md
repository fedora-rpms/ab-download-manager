# AB Download Manager for Fedora COPR

This package builds AB Download Manager 1.11.4 from the `v1.11.4` source
commit for Fedora 44, Fedora 45 and Fedora Rawhide on `x86_64`.

## COPR source settings

| Field | Value |
| --- | --- |
| Source type | SCM |
| Clone URL | `https://github.com/fedora-rpms/ab-download-manager.git` |
| Committish | `main` |
| Subdirectory | Repository root |
| Spec File | `ab-download-manager.spec` |
| Source build method | `make_srpm` |
| Chroots | `fedora-44-x86_64`, `fedora-45-x86_64`, `fedora-rawhide-x86_64` |

`make_srpm` needs network access in the source builder. The binary build can
run with Networking disabled. Run the same source step from a checkout on
Fedora with `make`, `rpm-build`, `curl` or `curl-minimal`, `python3`, `tar`
and `zstd` installed.

```sh
make -f .copr/Makefile srpm spec=ab-download-manager.spec outdir="$PWD/srpm"
```

The target verifies the application archive, Gradle 9.8.0 and Flathub's
pinned Maven lock against `.copr/sources.sha256`. It verifies each Maven file
against that lock and packs the same 1,686 repository paths as the openSUSE
`x86_64` package into one archive. The initial fetch uses roughly 630 MiB.
Gradle builds the desktop app from the SRPM in offline mode with its own
cache and Java toolchain downloads disabled.

## Dependencies

- Fedora OpenJDK 25 provides the build tools and the desktop JVM.
  The application image retains the three upstream jpackage launchers and
  uses `/usr/lib/jvm/java-25-openjdk` for the runtime. The launchers support
  the GUI, CLI and the native messaging host used by the browser extension.
- The runtime class path uses Fedora's `jetbrains-annotations` JAR. The
  Gradle build still resolves the pinned build dependencies from the SRPM.
- The app uses the system OpenGL, X11, fontconfig and systemd libraries.
  Skiko itself ships with the compiled renderer required by Compose.
- JNA 5.19.1, Rhino 1.9.1, SLF4J 2.0.20 and the pinned Kotlin and Compose
  libraries are included. Fedora 44 provides JNA 5.17, and the Fedora Rhino
  and SLF4J packages are on older API versions. Packaging those versions of
  the dependencies as separate RPMs would allow other applications to share
  them, at the cost of maintaining additional build recipes and compatibility
  with Fedora's own Java packages.

The packaged Mozilla Rhino source is available from Maven Central for
[rhino](https://repo.maven.apache.org/maven2/org/mozilla/rhino/1.9.1/rhino-1.9.1-sources.jar)
and [rhino-engine](https://repo.maven.apache.org/maven2/org/mozilla/rhino-engine/1.9.1/rhino-engine-1.9.1-sources.jar).
The launcher templates come from [Fedora OpenJDK 25](https://src.fedoraproject.org/rpms/java-25-openjdk).
Skiko 0.150.1 uses [Skia m150-1f14f1166a](https://github.com/JetBrains/skia/tree/m150-1f14f1166a).

## RPM checks

`%check` validates the desktop file, jpackage launchers, class path, Skiko
checksum and the CLI version. `ab-download-manager.rpmlintrc` filters Fedora
rpmlint's `invalid-soname` report for the private OpenJDK launcher library.
jpackage loads it by filename from the application's own directory.

```sh
rpmlint -r ab-download-manager.rpmlintrc ab-download-manager-*.x86_64.rpm
```

To update the package, review the release's wrapper version, the matching
Maven lock and its checksums, and the Java and native dependency versions in
the spec. The [openSUSE package](https://src.opensuse.org/Vertigo.Red/ab-download-manager)
and the [pinned Flathub recipe](https://github.com/flathub/com.abdownloadmanager.abdownloadmanager/tree/9ed68af6a847e7c035b66fb8789a93b6eef38305)
are the starting points for the offline dependency list.
