# Static/Distribution Split Build Guide

This document is the reproducible handoff for building the 7.1.0c client that
contains local songs plus an Arcaea-server download library.

## Why build tools are required

The current APKs are larger than 2 GiB. Windows Android `zipalign` versions 35
and 36 fail when the ZIP central-directory offset exceeds 2 GiB:

```text
Unable to open '...' as zip archive
```

The Android signer also cannot consume the ZIP64 placeholder offsets emitted by
the available large-file replacement. A successful build therefore needs:

1. **Microsoft OpenJDK 17** — runs `apksigner.jar`.
2. **Android build-tools 36** — provides official `apksigner.jar` and is the
   reference implementation for signing and alignment checks.
3. **heisai/zipalign** — Python replacement used only to copy and align APKs
   larger than 2 GiB on Windows.
4. **repair-large-apk-zip32.py** — converts the community tool's ZIP64 extra
   fields back to standard ZIP32 because every offset is still below 4 GiB.

These tools are disposable. Do not commit them. Every APK modification still
requires signing; alignment is required whenever copied entry offsets change.

## Inputs

```text
arcaea-client-work/output/Arcaea-Local-Static-Library-Rated.apk
to-do-songs/songs/
bg.zip
arcaea-client-work/output/Arcaea-Local-Static-Library.keystore
```

The existing APK must be signed by the same
`Arcaea-Local-Static-Library.keystore` when it will replace an installed
build. The keystore is ignored by Git and must not be published.

## Tool acquisition

```powershell
$toolRoot = Join-Path $env:TEMP "arcaea-build-tools"
New-Item -ItemType Directory -Force -Path $toolRoot | Out-Null

Invoke-WebRequest `
  -Uri "https://dl.google.com/android/repository/build-tools_r36_windows.zip" `
  -OutFile "$toolRoot\build-tools.zip"
Expand-Archive "$toolRoot\build-tools.zip" "$toolRoot\build-tools" -Force

Invoke-WebRequest `
  -Uri "https://aka.ms/download-jdk/microsoft-jdk-17.0.13-windows-x64.zip" `
  -OutFile "$toolRoot\jdk.zip"
Expand-Archive "$toolRoot\jdk.zip" "$toolRoot\jdk" -Force

$largeZip = Join-Path $toolRoot "heisai-zipalign"
New-Item -ItemType Directory -Force -Path $largeZip | Out-Null
$base = "https://cdn.jsdelivr.net/gh/heisai/zipalign@master/"
foreach ($file in @(
    "config.py",
    "log.py",
    "M_Zipfile.py",
    "zip_64.py",
    "zipalign.py",
    "zipentry.py"
)) {
    Invoke-WebRequest -Uri ($base + $file) `
      -OutFile (Join-Path $largeZip $file)
}
```

Expected tool paths after extraction:

```text
$toolRoot\build-tools\android-16\lib\apksigner.jar
$toolRoot\build-tools\android-16\zipalign.exe
$toolRoot\jdk\jdk-17.0.13+11\bin\java.exe
$toolRoot\heisai-zipalign\zipalign.py
```

## Build order

### 1. Merge the static song library

```powershell
python .\arcaea-client-work\merge-static-song-library.py
```

### 2. Apply the requested chart constants

```powershell
python .\arcaea-client-work\rerate-static-song-library.py
```

The rating map used by the script is:

```text
0/1 -> 6       2 -> 8+       3 -> 9        4 -> 9+
5   -> 10      6 -> 10+      7/8 -> 11     9 -> 11+
10  -> 12      11 -> 12+     12 -> 13      13 -> 13+
14  -> 14      15 -> 14+     16 -> 15
```

A displayed `+` is `ratingPlus=true` in the client and `+0.7` in the server
chart constant. For example, 8+ is stored in SQLite as `87`.

### 3. Split songs rated 11+ into the server library

```powershell
python .\arcaea-client-work\split-download-type-library.py
```

Current expected result:

```text
remote songs:          127
local added songs:      66
unchanged original:     31
APK entries:          8036
server runtime files:   297
```

`remote_dl=true` is song-level. If any actual difficulty is 11+, the client
downloads the whole song's charts and audio. Covers and backgrounds remain in
the APK because the Lost-MSth download whitelist does not serve them.

The split script also duplicates the cover into
`assets/songs/dl_<song_id>/base.jpg` and `base_256.jpg`. This is the cache path
examined by remote-download song cards; omitting it makes their artwork blank.
Remote song cards also load `assets/songs/dl_<song_id>/preview.ogg` before the
full song is downloaded. Add a short OGG preview file or FMOD throws an
uncaught native exception.

For a small functional placeholder:

```powershell
ffmpeg -hide_banner -loglevel error `
  -f lavfi -i anullsrc=r=44100:cl=stereo `
  -t 32 -c:a libvorbis -q:a 0 `
  "$env:TEMP\silent-preview.ogg"
```

The resulting file is only a few kilobytes. The full `base.ogg` remains
server-downloaded and is not replaced by this preview.

For an already split APK, the aliases can be added separately:

```powershell
python .\arcaea-client-work\add-download-cover-cache.py `
  --preview-ogg C:\path\to\preview.ogg
```

### 4. Align the large APK

Run from the community zipalign directory:

```powershell
$heisai = "$toolRoot\heisai-zipalign"
$unsigned = "<absolute path>\Arcaea-Local-DownloadLibrary-unsigned.apk"
$aligned = "<absolute path>\Arcaea-Local-DownloadLibrary-aligned.apk"

python "$heisai\zipalign.py" -f -v 4 $unsigned $aligned
```

The community tool may write a placeholder ZIP64 locator. Repair the ZIP32
central directory with:

```powershell
python .\arcaea-client-work\repair-large-apk-zip32.py $aligned
```

Expected output includes:

```text
restored_offsets: ...
locator_repaired: True
removed_trailer_bytes: 76
```

### 5. Sign and verify

```powershell
$java = "$toolRoot\jdk\jdk-17.0.13+11\bin\java.exe"
$apksigner = "$toolRoot\build-tools\android-16\lib\apksigner.jar"
$aligned = "<absolute path>\Arcaea-Local-DownloadLibrary-aligned.apk"
$keystore = "<absolute path>\Arcaea-Local-Static-Library.keystore"

& $java -Xmx6g -jar $apksigner sign `
  --ks $keystore `
  --ks-key-alias androiddebugkey `
  --ks-pass pass:android `
  --key-pass pass:android `
  --v1-signing-enabled false `
  --v2-signing-enabled true `
  --v3-signing-enabled true `
  $aligned

& $java -jar $apksigner verify --verbose $aligned
```

Required verification:

```text
Verified using v2 scheme (APK Signature Scheme v2): true
Verified using v3 scheme (APK Signature Scheme v3): true
```

The output may be renamed to:

```text
Arcaea-Local-DownloadLibrary.apk
```

The unused `*.idsig` file, unsigned APK, and aligned intermediate must be
deleted after installation succeeds.

## Server download library

`split-download-type-library.py` writes:

```text
arcaea-client-work/output/arcaea-download-library-11plus.zip
```

The ZIP contains:

```text
songlist
<song_id>/0.aff ... 4.aff
<song_id>/base.ogg
<song_id>/3.ogg                 optional
<song_id>/video*.mp4            optional
```

On `bm`:

```bash
cd /srv/arcaea-public
bash scripts/backup.sh

cd "/srv/arcaea-public/app/latest version/database/songs"
sudo unzip -o /tmp/arcaea-download-library-11plus.zip
sudo chown -R 10001:10001 .

cd /srv/arcaea-public
sudo docker compose up -d --build arcaea
```

The app source is copied into the Docker image at build time. **Copying files
under `app/latest version/database/songs` without rebuilding the image does not
update the running server.**

The root `songlist` is also copied by the ZIP. It must include every song so
server download authorization can expose the expected chart and audio bits.

## Client/server validation

1. Install the signed APK over the previous build with the same key.
2. Open the Arcaea pack and select a download-type song.
3. Confirm the client requests
   `/serve/download/<song_id>/...` and stores the downloaded files.
4. Play a downloaded chart and confirm the audio is found.
5. Upload one score and verify it appears in the server database.
6. Restart the client and confirm the downloaded assets remain cached.

## Cleanup after a successful build/install

Delete only temporary tools and intermediate APK files:

```powershell
Remove-Item -Recurse -Force "$toolRoot"
Remove-Item -Force "<output>\*-unsigned.apk"
Remove-Item -Force "<output>\*-aligned.apk"
Remove-Item -Force "<output>\*.idsig"
```

Keep:

```text
Arcaea-Local-DownloadLibrary.apk
Arcaea-Local-DownloadLibrary.apk.sha256
arcaea-download-library-11plus.zip
Arcaea-Local-Static-Library.keystore
build reports
```

Do not delete the original source APK, `to-do-songs`, the server database
backup, or the signing keystore merely because they are temporarily large.
