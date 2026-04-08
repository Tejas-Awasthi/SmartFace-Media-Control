# SmartFace Media Control

Automatically pauses and resumes media based on where you're looking.
Runs silently in the background.

---

## Features

* Looks away for **> 0.5s** → **Media pauses**
* Looks back at camera → **Rewinds 3s & resumes**
* Smooth detection using buffered gaze tracking
* Runs in background silently

---

## Requirements

Install basic dependencies:

```bash
pip install opencv-python numpy keyboard
pip install winrt-Windows.Media.Control winrt-Windows.Foundation
```

---

## Installing dlib

`pip install dlib` may fail on Windows. Use a prebuilt wheel instead:

1. Go to:
   https://github.com/z-mahmud22/Dlib_Windows_Python3.x

2. Download the correct `.whl` file for your Python version:

| Python Version | File                                    |
| -------------- | --------------------------------------- |
| 3.9            | dlib-19.22.99-cp39-cp39-win_amd64.whl   |
| 3.10           | dlib-19.22.99-cp310-cp310-win_amd64.whl |
| 3.11           | dlib-19.24.1-cp311-cp311-win_amd64.whl  |
| 3.12           | dlib-19.24.99-cp312-cp312-win_amd64.whl |
| 3.13           | dlib-20.0.99-cp313-cp313-win_amd64.whl  |
| 3.14           | dlib-20.0.99-cp314-cp314-win_amd64.whl  |

3. Install:

```bash
pip install <downloaded_file>
```

---

## Model Download

Download the facial landmark model:

https://github.com/italojs/facial-landmarks-recognition/raw/master/shape_predictor_68_face_landmarks.dat

Place it in your project directory and update the path in the code if necessary.

---

## Usage

```bash
python main.py
```

* Runs silently in the background
* Press `Ctrl + Shift + q` in terminal to stop

---

## Compatibility

* Windows only (uses WinRT media control)
* Python 3.9 – 3.14

---

## Notes

* Works best with good lighting and a front-facing camera
* Supports most media apps (Chrome, Edge, Spotify, etc.)

---

## How it works

* Uses **dlib facial landmarks** to estimate head pose (yaw)
* Applies **buffer smoothing** to avoid flickering
* Uses **WinRT API** to control system media playback

---

## Star the repo if you like it!