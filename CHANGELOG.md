# 📜 Changelog

All notable changes to WinDrop are listed here.
Versions use the `vMAJOR.MINOR.PATCH` scheme.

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
