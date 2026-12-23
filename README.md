# 📲 WinDrop

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white) ![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4?style=flat-square&logo=windows&logoColor=white) ![iPhone](https://img.shields.io/badge/iPhone-Safari-000000?style=flat-square&logo=apple&logoColor=white) ![No app](https://img.shields.io/badge/iPhone%20app-not%20needed-22C55E?style=flat-square) [![Tests](https://img.shields.io/github/actions/workflow/status/Ren0X1/WinDrop/tests.yml?branch=main&style=flat-square&label=tests&logo=githubactions&logoColor=white)](https://github.com/Ren0X1/WinDrop/actions/workflows/tests.yml) [![Release](https://img.shields.io/github/v/release/Ren0X1/WinDrop?style=flat-square&logo=github)](https://github.com/Ren0X1/WinDrop/releases/latest)

> **AirDrop doesn't talk to Windows.** WinDrop does. Double-click, scan a QR code with the iPhone camera, pick your photos. They're on the PC. 📸

No app on the iPhone, no cables, no iCloud, no accounts, no cloud. Everything goes straight over your own Wi-Fi at full speed, and it's simple enough for the whole family. 👨‍👩‍👧‍👦

<p align="center"><img src="assets/screenshot.png" alt="WinDrop on the PC and on the iPhone" width="820"></p>

> 🎬 **See it in action:** download **`WinDrop-Demo.html`** from the [latest release](https://github.com/Ren0X1/WinDrop/releases/latest) and open it in any browser. It plays the whole flow, PC and iPhone side by side, and works offline.

---

## 🚀 Quick start

1. ⬇️ Download **`WinDrop.exe`** from the [latest release](https://github.com/Ren0X1/WinDrop/releases/latest).
2. 🖱️ Double-click it. A page with a QR code opens on the PC.
3. 🛡️ The first time, Windows asks about the firewall: click **Allow access**.
4. 📷 Open the **Camera** on the iPhone, point it at the QR code and tap the link.
5. 📲 Tap **Choose files** → **Photo Library** (or **Choose File** for anything else) → select → **Add**.
6. ✅ Done. Files appear on the PC page and in `Pictures\WinDrop`.

Close the black window to turn WinDrop off. 🔌

> 💡 The iPhone and the PC must be on the **same Wi-Fi**. If nothing loads on the iPhone, check that Windows has that network set to **Private**.

---

## ✨ What it does

| | |
|---|---|
| 📷 **Photos & videos** | Straight from the Photos app, as many as you want at once |
| 📄 **Any file** | PDFs, documents, ZIPs… anything from the Files app |
| ⚡ **Fast** | Local network only, 3 files in parallel, live progress bar |
| 🕒 **Keeps the date** | Files keep their original date, so they sort properly |
| 🧷 **Never overwrites** | Same name twice? You get `IMG_0001 (1).JPG` |
| 🖥️ **Live list on the PC** | See what arrived, with an **Open folder** button |
| 🎨 **Clean interface** | Light and dark following the device, line icons, progress ring per transfer, smooth animations. Works with no internet |
| 🔐 **Private** | Each session gets a random key inside the QR link. Other people on the network can't send you files without it |

---

## ⌨️ Options

Running the `.exe` with no options is all you need. For the curious:

```bat
WinDrop.exe                          :: default: Pictures\WinDrop, port 8080
WinDrop.exe --dir "D:\Phone dump"    :: save somewhere else
WinDrop.exe --port 9999              :: use a specific port
WinDrop.exe --no-browser             :: don't open the QR page (QR is also printed in the console)
```

| Option | What it does |
|--------|--------------|
| `--dir PATH` | Folder where received files are saved (default `Pictures\WinDrop`) |
| `--port N` | Port to listen on (default: first free of 8080, 8000, 8888, 9000) |
| `--no-browser` | Don't open the QR page on the PC |
| `--version` | Print the version |

Running from source: `pip install -r requirements.txt` then `python windrop.py`.

---

## 🔍 How it works

| Step | Action |
|------|--------|
| 🌐 **Starts a tiny web server** | On your PC's local IP, only while the window is open |
| 🔑 **Makes a one-time key** | Random per session, embedded in the QR link |
| 📷 **Shows a QR code** | In the browser on the PC and in the console |
| 📲 **iPhone opens Safari** | A single big button; the file picker is iOS's own |
| 🎞️ **Animates locally** | anime.js and the Geist font are bundled in the `.exe` and served by WinDrop itself, so nothing loads from the internet |
| 📦 **Streams the files** | Written to disk in 1 MB chunks as `.part`, renamed when complete, so a cut connection never leaves half files |

> 📸 **HEIC or JPG?** When picking from **Photo Library**, iOS usually converts photos to JPG for compatibility. To keep the originals (HEIC/ProRAW), share them to **Files** first and pick them with **Choose File**.

---

## 📦 Requirements

- 🪟 Windows 10 / 11 (the `.exe` needs nothing else)
- 📱 Any iPhone or iPad with Safari, on the same Wi-Fi as the PC. Android works too 😉
- 🐍 Only to run from source: Python 3.10+ and [`qrcode`](https://pypi.org/project/qrcode/)

---

## 🗂️ Files

| File | Purpose |
|------|---------|
| `windrop.py` | The whole app: web server, iPhone page and PC page |
| `assets/icon.ico`, `assets/icon.png` | App icon |
| `assets/screenshot.png` | Screenshot for this README |
| `vendor/anime.min.js` | [anime.js](https://animejs.com) 3.2.2 (MIT), bundled for the animations |
| `vendor/geist.woff2` | [Geist](https://vercel.com/font) font (OFL), bundled for the interface |
| `demo/index.html` | Animated product demo, PC and iPhone side by side |
| `tools/build_demo.py` | Builds the single-file `WinDrop-Demo.html` (font and anime.js embedded) |
| `tools/make_icon.py` | Regenerates the icon with Pillow |
| `tests/` | Unit and HTTP upload tests |
| `requirements.txt` | Dependencies to run from source |

---

## ⚠️ Notes

- 🔐 Anyone on your network who sees the QR code could send you files while WinDrop is open. Close it when you're done.
- 🌐 Plain HTTP over your local network, so use it on your home Wi-Fi, not on public networks.
- 🧱 Some routers isolate devices from each other (guest networks, "AP isolation"). Use the main network.

---

> 🛠️ **WinDrop v1.1** by [Ren0X1](https://github.com/Ren0X1) · free to use.
