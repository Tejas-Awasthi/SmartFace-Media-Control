# SmartFace Media Control (Vibe Coded App)

Automatically pauses and resumes media based on where you're looking.
Runs silently in the background.

---

## Features

* Looks away for **> 0.5s** → **Media pauses**
* Looks back at camera → **Rewinds 3s & resumes**
* Smooth detection using buffered gaze tracking
* Head pose tracked on both **yaw (left/right)** and **pitch (up/down)** axes
* Live camera window showing gaze status, face mesh, and pose angles
* Runs in background silently

---

## Requirements

* Windows 10/11
* **Python 3.10** (required for MediaPipe — see setup below)

---

## Setup

MediaPipe does not support the latest Python versions, so the project runs inside a **Python 3.10 virtual environment**.

### 1. Install Python 3.10
Type this in your terminal
```bash
winget install -e --id Python.Python.3.10
```
Or manually download and install from [python.org](https://www.python.org/downloads/) <br>
Make sure `py -3.10` works in your terminal.

### 2. Create the venv and install dependencies

Run once:

```bat
setup.bat
```

This creates `venv_smartface/` and installs all dependencies automatically:

```
mediapipe==0.10.14
opencv-python
numpy
keyboard
winrt-Windows.Media.Control 
winrt-Windows.Foundation
```

---

## Usage

```bat
run.bat
```

Or manually:

```bash
venv_smartface\Scripts\python.exe main.py
```

* A camera window opens showing your face mesh and gaze status
* Press `Ctrl + Shift + Q` to stop

---

## Camera Window

The live preview shows:

| Element | Meaning |
|---|---|
| 🟢 Green dot + `LOOKING` | Gaze detected, media playing |
| 🔴 Red dot + `LOOKING AWAY` | Gaze lost, media will pause |
| `PLAYING` / `PAUSED` (top-right) | Current media state |
| Yellow dots | 6 landmark points used for pose estimation |
| Face mesh contours | Full 3D mesh overlay |
| Yaw / Pitch readout (bottom-left) | Live head angle in degrees |
| Grey guide lines | Yaw and pitch threshold boundaries |

Set `SHOW_WINDOW = False` in `main.py` to run fully headless.

---

## Configuration

All tunable values are at the top of `main.py`:

| Variable | Default | Description |
|---|---|---|
| `YAW_THRESHOLD` | `20` | Degrees left/right before "looking away" |
| `PITCH_THRESHOLD` | `25` | Degrees up/down before "looking away" |
| `BUFFER_SIZE` | `15` | Frames to smooth gaze over |
| `LOOK_AWAY_TRIGGER` | `0.5` | Seconds before pause fires |
| `COOLDOWN_PAUSE` | `2.0` | Min seconds between pause actions |
| `COOLDOWN_RESUME` | `0.5` | Min seconds between resume actions |
| `REWIND_SECONDS` | `3` | Seconds rewound on resume |
| `SHOW_WINDOW` | `True` | Show/hide the camera overlay window |
| `QUIT_HOTKEY` | `ctrl+shift+q` | Global hotkey to stop the script |

---

## Compatibility

* Windows only (uses WinRT media control)
* Python 3.10 (MediaPipe requirement)
* Works with most media apps: Chrome, Edge, Spotify, VLC, etc.

---

## How it works

* Uses **MediaPipe FaceMesh** (478 landmarks) to estimate head pose
* Solves yaw and pitch from 6 anatomical landmarks via `cv2.solvePnP`
* Applies **buffer smoothing** over 15 frames to avoid flickering
* Uses the **WinRT API** to control system media playback

---

## Notes

* Works best with good lighting and a front-facing camera
* No internet connection required — all processing is local

---

## Star the repo if you like it!