# 📜 Changelog

All notable changes to WinDrop are listed here.
Versions use the `vMAJOR.MINOR.PATCH` scheme.

## v1.1.0 — 2026-12-23

- 🎨 New interface on both screens: no emoji, one brand blue, Geist type and line icons for photos, videos and documents
- 🌗 Light and dark themes that follow the iPhone and Windows settings
- ⭕ iPhone shows a progress ring plus a bar per file, draws a tick when everything has arrived and offers **Send more**
- ❌ Failed files are marked in red with a hint to retry, instead of a generic error
- 🖥️ PC page: scan frame that pulses while waiting, live "Receiving from iPhone" status and rows that slide in as files land
- 🎞️ Animations with anime.js 3.2.2; anime.js and the Geist font are bundled inside the `.exe`, so nothing loads from the internet
- ♿ Animations turn off when the device asks for reduced motion
- 🎬 `WinDrop-Demo.html`: animated product demo with the PC and iPhone side by side, attached to every release
- 🧪 Tests for the bundled files and a check that no emoji is left in the pages

## v1.0.0 — 2026-12-01

- 🆕 One `WinDrop.exe`: double-click and the iPhone can send photos, videos and any file to the PC over Wi-Fi
- 📷 QR code on the PC (browser page and console): scan it with the iPhone camera, no app to install
- 📲 Big "Choose files" button in Safari, multi-select from Photos or Files, 3 uploads in parallel with a live progress bar
- 📁 Saves to `Pictures\WinDrop`, keeps the original file date and never overwrites (`IMG_0001 (1).JPG`)
- 🖥️ Live list of received files on the PC with an **Open folder** button
- 🔐 Random key in the QR link per session: other devices on the network can't upload without scanning it
- 🛡️ File names are sanitized (no `..\` tricks), the PC page only answers to the PC itself
- ⌨️ `--port`, `--dir`, `--no-browser` and `--version` options
- 🧪 Unit + HTTP tests and CI on Windows + Linux; releases build the `.exe` automatically
