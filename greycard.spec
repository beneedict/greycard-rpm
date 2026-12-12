# greycard (Rust/Slint) als RPM, gebaut aus dem Tag-Archiv von GitHub.
# Der Bau braucht Netz: Cargo laedt die Crates und den git-gepinnten
# rawler-Fork, und scripts/ort-dylib.sh holt ONNX Runtime und Dawn von
# cdn.pyke.io und linkt daraus libonnxruntime.so. In COPR deshalb das
# Projekt mit "--enable-net on" anlegen.
#
# Die Binaries linken weder ONNX Runtime noch Dawn: greycard-ai laedt sie
# beim ersten Modell aus dem Verzeichnis der Executable. Beide Bibliotheken
# liegen deshalb neben den Binaries in %%{_libexecdir}/greycard, und
# %%{_bindir} enthaelt nur Wrapper.
#
# Nur x86_64: pykes ONNX-Runtime- und Dawn-Build, aus denen ort-dylib die
# Bibliotheken macht, gibt es fuer Linux nur fuer x86_64.

# Das Cargo-Profil setzt strip = true. Es gibt keine Debug-Informationen.
%global debug_package %{nil}

Name:           greycard
Version:        0.14.1
Release:        1%{?dist}
Summary:        Raw photo editor with a scene-referred color pipeline

License:        GPL-3.0-or-later
URL:            https://github.com/jessolmstead/greycard
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz#/greycard-%{version}.tar.gz

ExclusiveArch:  x86_64

BuildRequires:  cargo >= 1.98
BuildRequires:  rust >= 1.98
BuildRequires:  gcc
BuildRequires:  gcc-c++
BuildRequires:  make
BuildRequires:  binutils
BuildRequires:  pkgconf-pkg-config
BuildRequires:  lcms2-devel
BuildRequires:  fontconfig-devel
BuildRequires:  wayland-devel
BuildRequires:  libxkbcommon-devel
BuildRequires:  desktop-file-utils

Requires:       hicolor-icon-theme
# wgpu laedt den Vulkan-Loader zur Laufzeit; ohne ihn startet der Editor nicht.
Requires:       vulkan-loader

%description
greycard is a raw photo editor that works on the light the camera caught.
It edits in a scene-referred, linear Rec.2020 pipeline, keeps edits in XMP
sidecars beside the files instead of a catalog, and runs the demosaic,
denoise and masks on the GPU through Vulkan.

The package carries the command line as "greycard" and the editor as
"greycard-ui".

%prep
%autosetup -n greycard-%{version}

%build
# Fedora setzt RUSTFLAGS mit -Cdebuginfo=2 -Ccodegen-units=1 -Cstrip=none
# und ueberschreibt damit das Cargo-Profil von upstream (debuginfo 0,
# codegen-units 16, strip). Das Paket braucht keine Debug-Info
# (%%global debug_package %%{nil}), und greycard-slint mit 64 MB
# generiertem Code wird so als ein LLVM-Modul mit voller Debug-Info
# uebersetzt: weit ueber 6,9 GiB, auf dem tmpfs-Chroot von COPR im RAM.
# Ohne die Variablen gilt das Profil aus Cargo.toml, wie in release.yml.
unset RUSTFLAGS

export CARGO_HOME="$PWD/.cargo-home"
# Die Versionsstempelung des Build-Skripts: kein "dirty", kein git noetig.
export GREYCARD_RELEASE=1

# ONNX Runtime als libonnxruntime.so aus pykes statischem Build, mit Dawn
# daneben, in target/release. Vor dem Cargo-Bau, damit ein fehlgeschlagener
# Download in Sekunden scheitert statt nach einer Stunde.
scripts/ort-dylib.sh release

# target/ort-dylib/<hash>/src ist nur das entpackte Archiv von pyke
# (libonnxruntime.a und Dawn). Die Bibliotheken liegen als eigene Dateien
# in lib/ daneben, und target/release/ zeigt als Symlink dorthin. Der
# Cargo-Bau liest src/ nicht: ort ist load-dynamic und linkt nichts. In
# COPR liegt target/ auf tmpfs, also das Entpackte weg, bevor
# greycard-slint den Speicher braucht (rund 129 MiB).
rm -rf target/ort-dylib/*/src

# Zwei Stufen: greycard-slint (64 MB generierter UI-Code) braucht allein
# 6,5 bis 6,9 GiB in einem rustc-Prozess, unabhaengig von opt-level und
# Jobzahl. Laufen drei weitere rustc-Prozesse daneben, lagert der Builder
# mit 7,6 GiB aus und kommt nicht voran.
#
# Stufe 1 baut mit allen Kernen jedes Fremdpaket aus dem Baum der beiden
# Binaries. Die Liste kommt aus cargo tree, als name@version. Sie nennt
# nur Fremdpakete: dann loest Cargo die Features ueber den ganzen
# Workspace auf, und das ergibt dieselben Units wie in Stufe 2 (laut
# --unit-graph). Steht ein Mitglied in der Liste (-p greycard-cli),
# gelten nur dessen Features, und Stufe 2 uebersetzt 593 von 872 Units
# einspurig neu. Namen mit zwei Versionen bleiben weg: ihre Bibliotheken
# kollidierten in target/release. Sie entstehen als Abhaengigkeit.
export CARGO_BUILD_JOBS=%{_smp_build_ncpus}
# Ein Fehler von cargo tree soll hier scheitern und nicht erst bei test -n:
# in einer Pipeline ohne pipefail kam nur dessen irrefuehrende Meldung.
baume=$(cargo tree --locked -p greycard-ui -p greycard-cli \
    -e normal,no-proc-macro --prefix none --format '{p}')
fremd=$(printf '%s\n' "$baume" |
    awk 'NF >= 2 && $3 !~ /^\(\// { name[$1 "@" substr($2, 2)] = $1 }
         END { for (s in name) n[name[s]]++
               for (s in name) if (n[name[s]] == 1) print "-p", s }')
# Ohne Liste baute Cargo den ganzen Workspace, greycard-slint inklusive.
test -n "$fremd"
cargo build --locked --release --lib $fremd

# Stufe 2 baut einspurig, was bleibt: die greycard-Crates, slint-build,
# greycard-slint und greycard-ui.
export CARGO_BUILD_JOBS=1
cargo build --locked --release -p greycard-ui -p greycard-cli

%install
install -d %{buildroot}%{_libexecdir}/greycard
install -m 0755 target/release/greycard target/release/greycard-ui \
    %{buildroot}%{_libexecdir}/greycard/
install -m 0644 target/release/libonnxruntime.so target/release/libwebgpu_dawn.so \
    %{buildroot}%{_libexecdir}/greycard/

# Die Binaries suchen die beiden Bibliotheken neben sich, deshalb liegt das
# eigentliche Programm in %%{_libexecdir} und %%{_bindir} hat nur Wrapper.
install -d %{buildroot}%{_bindir}
for b in greycard greycard-ui; do
    cat > %{buildroot}%{_bindir}/$b <<EOF
#!/bin/sh
exec %{_libexecdir}/greycard/$b "\$@"
EOF
    chmod 0755 %{buildroot}%{_bindir}/$b
done

desktop-file-install --dir=%{buildroot}%{_datadir}/applications assets/greycard.desktop

install -Dpm 0644 assets/icon/greycard.svg \
    %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/greycard.svg
install -Dpm 0644 assets/icon/application-x-greycard-edit.svg \
    %{buildroot}%{_datadir}/icons/hicolor/scalable/mimetypes/application-x-greycard-edit.svg
install -Dpm 0644 packaging/linux/greycard.xml \
    %{buildroot}%{_datadir}/mime/packages/greycard.xml

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/greycard.desktop

# Wie upstream im Release: die Binaries duerfen ONNX Runtime und Dawn nicht
# beim exec laden, sonst stirbt ein Prozessor ohne AVX2 vor main.
for b in greycard greycard-ui; do
    if readelf -d %{buildroot}%{_libexecdir}/greycard/$b |
        grep -Eqi 'onnxruntime|webgpu_dawn'; then
        echo "$b linkt ONNX Runtime oder Dawn beim exec" >&2
        exit 1
    fi
done

%{buildroot}%{_libexecdir}/greycard/greycard --version | grep -F %{version}

%files
%license LICENSE
%doc README.md
%doc packaging/notices/bundled.txt
%doc packaging/notices/ported.txt
%doc packaging/notices/onnxruntime-ThirdPartyNotices.txt
%{_libexecdir}/greycard/
%{_bindir}/greycard
%{_bindir}/greycard-ui
%{_datadir}/applications/greycard.desktop
%{_datadir}/icons/hicolor/scalable/apps/greycard.svg
%{_datadir}/icons/hicolor/scalable/mimetypes/application-x-greycard-edit.svg
%{_datadir}/mime/packages/greycard.xml

%changelog
* Sat Dec 12 2026 Benedikt Nimmervoll <nimmervoll.benedikt+copr@gmail.com> - 0.14.1-1
- Update auf greycard 0.14.1

* Mon Dec 07 2026 Benedikt Nimmervoll <nimmervoll.benedikt+copr@gmail.com> - 0.14.0-1
- Update auf greycard 0.14.0

* Sun Nov 29 2026 Benedikt Nimmervoll <nimmervoll.benedikt+copr@gmail.com> - 0.13.1-2
- Fedoras RUSTFLAGS nicht anwenden (debuginfo=2, codegen-units=1)
- Entpacktes ONNX-Runtime-Archiv vor dem Cargo-Bau loeschen

* Sun Nov 29 2026 Benedikt Nimmervoll <nimmervoll.benedikt+copr@gmail.com> - 0.13.1-1
- Update auf greycard 0.13.1

* Sun Nov 29 2026 Benedikt Nimmervoll <nimmervoll.benedikt+copr@gmail.com> - 0.13.0-2
- greycard-slint einspurig bauen (6,9 GiB in einem rustc-Prozess)

* Sat Nov 28 2026 Benedikt Nimmervoll <nimmervoll.benedikt+copr@gmail.com> - 0.13.0-1
- Erstes Paket: greycard 0.13.0, gebaut aus dem Quellcode
