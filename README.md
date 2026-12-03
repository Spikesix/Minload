# Minload Studio <img src="minload/assets/logo.png" alt="" width="48" align="right" />

Minload Studio is a desktop app for downloading and converting media with **yt-dlp** and **FFmpeg**.

**Source version:** 26.4.0 Beta

![Download page, with Adjust open](docs/screenshots/06-download.png)

## Download

The [26.3.1 Beta release](https://github.com/Spikesix/Minload/releases/tag/v26.3.1-beta) contains the published Windows packages.

- **`Minload-Studio-26.3.1-win64-Setup.exe`**: installer. Installs for the current user (no admin rights), adds a Start-menu entry and an uninstaller.
- **`Minload-Studio-26.3.1-win64-portable.zip`**: portable. Extract it to a writable folder with a short path and run `Minload Studio.exe`. Settings, history and engines are kept in a `data` folder next to the program.

Requires Windows 10 or 11 (64-bit). Python is not needed.

The app is not code-signed, so Windows SmartScreen may show a warning on first run (**More info > Run anyway**).

## Features

- Download video or audio from one or more links, playlists and channels
- Download playlists kept outside a site, each into its own folder: a NewPipe backup (`.zip` or `newpipe.db`), a Google Takeout or LastWave export (`.csv`, `.m3u`), or a NewPipe share link. The selected profile’s archive shows which tracks were recorded previously
- Preview a link before downloading (title, thumbnail, duration, available quality, size)
- Optional adjustments for a download: a part of the video, playlist items, subtitles, file name style, speed limit
- Write the title, artist, date and cover into downloaded files, and save the cover as a JPG beside them
- Progress bar, speed and time left for every download and conversion
- Convert up to 20 local files to MP4, MKV, MOV, WebM, AVI, MP3, M4A, Opus, OGG, FLAC or WAV, with optional trim, size, resolution, frame rate, audio track and volume adjustments
- History of downloads and conversions
- First-run setup for the engines: use copies already installed on the computer, or download the official releases into Minload's folder
- Engine version check and updates from inside the app

## Changes

See [CHANGELOG.md](CHANGELOG.md). Version 26.3 adds the Adjust step for downloads and conversions, embedded metadata and cover options, and fixes downloads into folders with long paths.

### What changed from 25.0.1

Version 26.2 is a rewrite in Python and Qt Quick (PySide6). The 25.0.1 C++ version is still available in the [v25.0.1-beta release](https://github.com/Spikesix/Minload/releases/tag/v25.0.1-beta).

| 25.0.1 | 26.3 |
|---|---|
| <img src="docs/screenshots/legacy/25.0.1-main.png" alt="25.0.1 main window" /> | <img src="docs/screenshots/06-download.png" alt="26.3 Download page" /> |
| <img src="docs/screenshots/legacy/25.0.1-download.png" alt="25.0.1 download window" /> | <img src="docs/screenshots/15-engines.png" alt="26.3 Engines page" /> |

| | 25.0.1 | 26.2 |
|---|---|---|
| Downloads | Audio only | Video and audio, multiple links, playlists |
| Progress | yt-dlp command output | Progress bar, speed, time left |
| Conversion | Separate window | Batch conversion, up to 20 files |
| yt-dlp / FFmpeg | Install manually and add to PATH | Detected automatically, or downloaded by the app |
| History | No | Yes |
| Distribution | Installer | Installer and portable zip |

## Screenshots

| Import playlists (26.4.0 Beta) | Choose audio and metadata |
|---|---|
| <img src="docs/screenshots/17-playlist-import.png" width="360"> | <img src="docs/screenshots/18-playlist-output.png" width="360"> |

| Queue the next playlist | Import at the minimum window size |
|---|---|
| <img src="docs/screenshots/19-playlist-queue.png" width="360"> | <img src="docs/screenshots/20-playlist-minimum.png" width="360"> |

| First run | Engines being downloaded |
|---|---|
| <img src="docs/screenshots/01-setup-guide.png" alt="First-run setup" /> | <img src="docs/screenshots/04-setup-downloading.png" alt="Engines downloading" /> |

| Setup finished | Settings |
|---|---|
| <img src="docs/screenshots/05-setup-ready.png" alt="Setup finished" /> | <img src="docs/screenshots/16-settings.png" alt="Settings" /> |

| Download: Adjust | Download: Output, with metadata and cover |
|---|---|
| <img src="docs/screenshots/06-download.png" alt="Adjust step of the Download page" /> | <img src="docs/screenshots/07-download-output.png" alt="Output step with the metadata and cover switches" /> |

## Engines

Minload does not include the engines. On first run it finds copies already on the computer or downloads them from their official GitHub releases.

- [yt-dlp](https://github.com/yt-dlp/yt-dlp): downloading (required for Download)
- [FFmpeg / FFprobe](https://github.com/BtbN/FFmpeg-Builds): merging and conversion (required for Download and Convert)
- [Deno](https://github.com/denoland/deno): optional, needed by yt-dlp for some YouTube formats

Downloaded engines are checked against the SHA-256 published on GitHub before use.

## Building from source

Requires Python 3.10–3.14.

- Run from source on Windows: `START-MINLOAD.cmd` (creates a local `.venv` and installs PySide6). On Linux/macOS: `sh scripts/start-unix.sh`.
- Tests: `CHECK-MINLOAD.cmd`, or `python -m unittest discover -s tests -v` and `python -m minload --smoke-test`.
- Release build: `python -m pip install ".[build]"` then `python scripts/build.py`. It runs the tests and the smoke test first and stops if any fails, then creates the portable zip and, if [Inno Setup 6](https://jrsoftware.org/isinfo.php) is installed, the installer (`scripts/Minload.iss`).

## License

MIT, see [LICENSE](LICENSE). Release builds include Qt for Python (LGPL-3.0) and the Overpass font (SIL OFL 1.1).

## Acknowledgements

Thanks to the developers of yt-dlp, FFmpeg and Deno.
