# Changelog

## 26.4.0 Beta

### Added

- Import playlists from NewPipe backups and share links, Google Takeout CSV exports, LastWave CSV exports, and M3U/M3U8 files. Select playlists and name their output folders before queueing.
- Compare imported YouTube tracks with the download archive for the selected format and quality.

### Improved

- Audio metadata uses the playlist title as the album when metadata writing is enabled and the track has neither an album nor a series.
- The download queue accepts another playlist while a job is active. It shows progress across the whole imported playlist, continues past unavailable tracks, and reports saved files, failures and filename conflicts.
- Playlist selection and folder editing keep keyboard focus and fit the minimum window size.

### Installer

- Upgrade checks from 26.3.0 and 26.3.1 confirm that settings, history and saved media are preserved. Direct upgrades from 26.3.0 retain the 26.3.1 safeguard that removes only obsolete program DLLs verified against the original package.

Thanks to SKOHscripts for the album fallback, playlist import and queue contributions. [PR #1](https://github.com/Spikesix/Minload/pull/1) · [PR #2](https://github.com/Spikesix/Minload/pull/2) · [PR #6](https://github.com/Spikesix/Minload/pull/6)

## 26.3.1

- Downloads finish in a private work folder before Minload publishes the media and records it in the download archive. Interrupted jobs can be retried without adopting partial output.
- Downloads to the same folder coordinate across Minload windows. Existing files are kept on name collisions.
- Windows stops the whole engine process tree on cancel or application exit.
- Based on the staging fix contributed by SKOHscripts in [PR #5](https://github.com/Spikesix/Minload/pull/5).

## 26.3.0 Beta

### Added
- Download page, Output: three separate switches, remembered between sessions:
  - **Write the title, artist and date**: embeds the metadata (and chapters, where the format supports them) with yt-dlp's `--embed-metadata`.
  - **Add the cover picture**: embeds the thumbnail as cover art (`--embed-thumbnail`) in MP4, MKV, MP3, M4A, Opus and FLAC. Turned off for WAV and WebM, which have no place for a picture.
  - **Save the cover as a JPG image**: writes the thumbnail beside each downloaded file, with the same name (`--write-thumbnail`, converted to JPG). One image per item in playlists, no separate playlist image.
  - The switches apply to single links, multiple links and playlists alike. All are off by default.
- Download page, **Adjust**: an optional step between Inspect and Output, closed and set to "No changes" by default. It applies to the current link only:
  - Part: download only a section, by start and end time, with an option to cut on the exact second (re-encodes the part).
  - Items: choose playlist items, like `1-5, 8, 10`.
  - Subtitles: add the site's subtitles in chosen languages, optionally with automatic captions.
  - File name: Title + format (as before), Title only, or Channel – Title.
  - Speed: limit the download speed.
- Convert page, **Adjust**: an optional step for the batch: trim a part, keep the original quality (no re-encoding), Smaller file / Balanced / Higher quality, a target file size, resolution, frame rate, remove the sound, even out the volume, choose the audio tracks, and keep or drop the subtitles.

### Changed
- Conversions keep every audio track and the subtitles the target format can hold, converting text subtitles where needed. 26.2 kept only the first video and audio track.
- A stopped playlist says how many files had already been saved, instead of reporting that nothing arrived.

### Fixed
- Downloads failed with "unable to open for writing" when the folder path and the title together exceeded the Windows 260-character path limit. File names are now shortened, only as much as needed, so the full path of the file and of every temporary, subtitle and cover file written beside it stays within the limit. No registry change or administrator rights are needed. If a folder's path is too long for any usable name, Minload says so before the download starts.
- Conversions shorten the output name the same way when the folder path is long.
- A part of a video (Adjust > Part) no longer carries the whole video's chapters at the wrong times.
- FLAC downloads no longer ask for chapters, which the format cannot hold.

## 26.2.0 Beta

- Rewrite in Python and Qt Quick (PySide6), with a new interface.
- Video and audio downloads, multiple links, playlists and channels.
- Link preview before downloading.
- Progress bar, speed and time left for downloads and conversions.
- Batch conversion of up to 20 files (MP4, MKV, MOV, WebM, AVI, MP3, M4A, Opus, OGG, FLAC, WAV).
- History of downloads and conversions.
- yt-dlp, FFmpeg and Deno are detected on the computer or downloaded by the app.
- Portable zip in addition to the installer.

## 25.0.1 Beta

- C++ version: audio downloads through yt-dlp and a separate conversion window.
