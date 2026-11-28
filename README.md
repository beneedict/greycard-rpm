# greycard als RPM (Fedora COPR)

Dieses Repository baut [greycard](https://github.com/jessolmstead/greycard) als RPM aus dem
Quellcode. COPR baut das Paket und stellt es als `dnf`-Repository bereit:
https://copr.fedorainfracloud.org/coprs/beneedict/greycard/

## Was das Paket ist

- Zwei Binaries: `greycard-ui` (der Editor) und `greycard` (Kommandozeile, u. a.
  `greycard export`).
- Gebaut mit `cargo build --locked --release -p greycard-ui -p greycard-cli` aus dem
  Tag-Archiv, also dieselben Quellen wie das offizielle Release, aber gegen die
  Bibliotheken von Fedora (lcms2, fontconfig, Wayland, xkbcommon).
- `libonnxruntime.so` und `libwebgpu_dawn.so` entstehen im Bau aus pykes Builds
  (`scripts/ort-dylib.sh`) und liegen wie upstream neben den Binaries. Die
  Binaries linken sie nicht; `greycard-ai` lädt sie beim ersten Modell.
- Ohne das Feature `nikon-he`: der JPEG-XS-Decoder ist lizenzpflichtig, deshalb
  bleibt er wie in jedem offiziellen Build aus. Nikon High Efficiency RAWs öffnen
  damit nicht.

### Ablage

Die Binaries suchen ONNX Runtime und Dawn im eigenen Verzeichnis. Deshalb liegt das
eigentliche Programm in `/usr/libexec/greycard/` und `/usr/bin` enthält nur zwei
Wrapper:

```
/usr/bin/greycard        -> /usr/libexec/greycard/greycard
/usr/bin/greycard-ui     -> /usr/libexec/greycard/greycard-ui
/usr/libexec/greycard/   Binaries, libonnxruntime.so, libwebgpu_dawn.so
```

## Dateien

| Datei | Zweck |
|---|---|
| `greycard.spec` | RPM-Spec. Der Bau lädt Crates, den rawler-Fork und ONNX Runtime/Dawn aus dem Internet. |
| `make-srpm.sh` | Lädt das Quellarchiv des Tags und erzeugt das SRPM in `out/`. |
| `copr-custom.sh` | Skript für die COPR-Quellmethode „Custom“. Holt Spec und Quellen in COPR. |
| `scripts/bump.sh` | Setzt die Version und legt einen Changelog-Eintrag an. |
| `.github/workflows/update.yml` | Prüft täglich auf neue Releases, schreibt die Version auf `main` und ruft den COPR-Webhook. |
| `.github/workflows/copr.yml` | Startet den COPR-Bau bei Spec-Änderungen auf `main` (von Hand gepusht) oder per „Run workflow“. |

## Voraussetzungen

1. Installiere die Werkzeuge: `sudo dnf install mock rpmdevtools rpmlint copr-cli`
2. Füge deinen Benutzer zur Gruppe `mock` hinzu: `sudo usermod -aG mock $USER`
3. Melde dich ab und wieder an.

## Lokal bauen und testen

1. Erzeuge das SRPM: `./make-srpm.sh`
2. Baue das RPM mit Netzwerk:
   `mock -r fedora-45-x86_64 --enable-network --rebuild out/greycard-0.13.0-1.fc45.src.rpm`
3. Das RPM liegt danach in `/var/lib/mock/fedora-45-x86_64/result/`.
4. Prüfe das RPM: `rpmlint /var/lib/mock/fedora-45-x86_64/result/greycard-0.13.0-1.fc45.x86_64.rpm`

Der erste Bau lädt rund 700 Crates, den rawler-Fork und ONNX Runtime samt Dawn
zusammen etwa 200 MB. Rechne mit 30 bis 60 Minuten; danach hält Cargo den Cache im
Build-Verzeichnis.

## COPR einrichten (einmalig)

1. Lege das Projekt mit Netzwerk beim Bau an:

```
copr-cli create greycard \
    --chroot fedora-44-x86_64 --chroot fedora-45-x86_64 \
    --enable-net on \
    --description "greycard – RAW-Editor mit szenenbezogener Farbpipeline (https://github.com/jessolmstead/greycard), aus dem Quellcode gebaut. Ohne Nikon High Efficiency (nikon-he) und ohne WebGPU-Fallback."
```

2. Trage das Paket mit der Quellmethode „Custom“ ein:

```
copr-cli add-package-custom greycard --name greycard --script copr-custom.sh \
    --script-builddeps "git curl rpmdevtools" \
    --script-chroot fedora-latest-x86_64 --webhook-rebuild on --timeout 43200
```

`--timeout 43200` erlaubt 12 Stunden pro Bau; nötig ist das nur als Sicherheitsnetz.

3. Trage den Webhook ein: COPR → „Settings“ → „Integrations“ → „Custom webhook“.
   Die Adresse braucht den Paketnamen am Ende, sonst antwortet COPR mit
   `PACKAGE_NAME_REQUIRED`:

```
https://copr.fedorainfracloud.org/webhooks/custom/<ID>/<UUID>/greycard/
```

   Sie gehört ins GitHub-Repo als Secret `COPR_WEBHOOK_URL`:

```
printf '%s' 'https://copr.fedorainfracloud.org/webhooks/custom/<ID>/<UUID>/greycard/' \
    | gh secret set COPR_WEBHOOK_URL
```

4. Erlaube Actions das Schreiben: „Settings“ → „Actions“ → „General“ →
   „Workflow permissions“ → „Read and write permissions“.

Bau von Hand starten: `copr-cli build-package greycard --name greycard`

## Neue greycard-Version (automatisch)

`update.yml` prüft jeden Tag um 05:23 UTC das neueste Release von greycard.
Starten von Hand: „Actions“ → „Neue greycard-Version“ → „Run workflow“, optional
mit Version.

1. Ist das Release neuer als `Version:` in `greycard.spec`, klont der Workflow das
   Tag und prüft, dass Tag und Workspace-Version übereinstimmen, dass ein Lockfile
   da ist und dass `cargo metadata --locked` aufgeht.
2. `scripts/bump.sh` setzt Version und Changelog und committet auf `main`.
3. Danach ruft `update.yml` den COPR-Webhook auf. Das muss der Workflow selbst
   tun: Pushes mit dem `GITHUB_TOKEN` starten keine anderen Workflows, `copr.yml`
   läuft dabei also nicht an. Der Webhook-Aufruf kommt erst nach einem
   erfolgreichen Push und nur, wenn wirklich eine neue Version anstand.
   COPR klont `beneedict/greycard-rpm`, lädt das Tag-Archiv und baut.
   `copr.yml` bleibt für von Hand gepushte Spec-Änderungen und
   „Run workflow“.

Schlägt die Prüfung fehl, öffnet der Workflow ein Issue und lässt die Version
stehen. Schlägt der COPR-Bau fehl, bleibt die letzte gute Version im Repository
installierbar; die Logs stehen im COPR-Bau.

## Installieren

```
sudo dnf copr enable beneedict/greycard
sudo dnf install greycard
```

Updates kommen danach mit `sudo dnf upgrade`.

## Bekannte Punkte

- **Nur x86_64.** pyke veröffentlicht ONNX Runtime und Dawn für Linux nur für
  x86_64; auf aarch64 entstünde kein `libonnxruntime.so`.
- **Vulkan nötig.** Ohne Vulkan-Treiber (Intel/AMD: `mesa-vulkan-drivers`, NVIDIA:
  das Treiberpaket) startet der Editor nicht.
- **KI-Modelle und Lensfun-Datenbank** lädt die App beim ersten Gebrauch nach
  `~/.cache/greycard` bzw. den Lensfun-Pfad. Das Paket enthält sie nicht.
- **Neben dem offiziellen Tarball installierbar?** `install.sh` legt nach
  `~/.local/bin`; dessen `greycard-ui` gewinnt nur, wenn `~/.local/bin` vor
  `/usr/bin` im `PATH` liegt. Vor dem ersten RPM-Start ein altes
  `~/.local/bin/greycard*` entfernen.
- **Sidecars sind nicht abwärtskompatibel.** Jede Minor-Version schreibt
  Sidecars, die die vorige nicht mehr liest. Nicht ohne Sicherung downgraden.
- **Kein Metainfo/AppStream**, weil upstream keins mitliefert.
- **THIRD-PARTY-NOTICES** wird nicht neu erzeugt: das braucht `cargo-about`
  0.9.3 und einen `cargo fetch` über alle Plattformen. Mitgeliefert sind die
  Lizenztexte aus dem Quellbaum (`packaging/notices/`).
