import cv2
import dlib
import numpy as np
import asyncio
import time
import threading
import keyboard
import winrt.windows.media.control as wmc


# ── Config ────────────────────────────────────────────────────────
LANDMARK_MODEL    = r"shape_predictor_68_face_landmarks.dat"
YAW_THRESHOLD     = 20       # degrees left/right before considered "looking away"
BUFFER_SIZE       = 15       # frames to smooth gaze over (higher = more stable)
LOOK_AWAY_TRIGGER = 0.5      # seconds looking away before pausing
COOLDOWN_PAUSE    = 2.0      # seconds between pause actions
COOLDOWN_RESUME   = 0.5      # seconds between resume actions
REWIND_SECONDS    = 3        # seconds to rewind on resume
RESIZE_FACTOR     = 0.5      # scale factor for face detection (lower = faster)
QUIT_HOTKEY       = "ctrl+shift+q"   # hotkey to stop the script


# ── Face detection setup ──────────────────────────────────────────
detector  = dlib.get_frontal_face_detector()
predictor = dlib.shape_predictor(LANDMARK_MODEL)

MODEL_POINTS = np.array([
    ( 0.0,    0.0,    0.0),
    ( 0.0,  -330.0,  -65.0),
    (-165.0,  170.0, -135.0),
    ( 165.0,  170.0, -135.0),
    (-150.0, -150.0, -125.0),
    ( 150.0, -150.0, -125.0),
])


# ── Gaze detection ────────────────────────────────────────────────
def get_yaw(landmarks, img_w, img_h):
    image_points = np.array([
        (landmarks.part(30).x, landmarks.part(30).y),
        (landmarks.part(8).x,  landmarks.part(8).y),
        (landmarks.part(36).x, landmarks.part(36).y),
        (landmarks.part(45).x, landmarks.part(45).y),
        (landmarks.part(48).x, landmarks.part(48).y),
        (landmarks.part(54).x, landmarks.part(54).y),
    ], dtype=np.float64)

    cam_matrix = np.array([
        [img_w, 0,     img_w / 2],
        [0,     img_w, img_h / 2],
        [0,     0,     1        ]
    ], dtype=np.float64)

    _, rvec, _ = cv2.solvePnP(MODEL_POINTS, image_points, cam_matrix, np.zeros((4, 1)))
    rmat, _    = cv2.Rodrigues(rvec)
    yaw_rad    = np.arctan2(rmat[1][0], rmat[0][0])
    return np.degrees(yaw_rad)


def check_gaze(yaw):
    if yaw < -YAW_THRESHOLD:
        return False
    elif yaw > YAW_THRESHOLD:
        return False
    else:
        return True


# ── Media control ─────────────────────────────────────────────────
def run_async(coro):
    threading.Thread(target=lambda: asyncio.run(coro), daemon=True).start()


async def pause_media():
    try:
        sessions = await wmc.GlobalSystemMediaTransportControlsSessionManager.request_async()
        current  = sessions.get_current_session()
        if current:
            await current.try_pause_async()
            print("⏸  Media PAUSED")
    except Exception as e:
        print(f"Pause error: {e}")


async def resume_media_with_rewind():
    try:
        sessions      = await wmc.GlobalSystemMediaTransportControlsSessionManager.request_async()
        current       = sessions.get_current_session()
        if current:
            timeline      = current.get_timeline_properties()
            current_ticks = int(timeline.position.total_seconds() * 10 ** 7)
            new_pos       = max(0, current_ticks - int(REWIND_SECONDS * 10 ** 7))
            await current.try_change_playback_position_async(new_pos)
            await current.try_play_async()
            print(f"▶  Rewound {REWIND_SECONDS}s and RESUMED")
    except Exception as e:
        print(f"Resume/rewind error: {e}")
        try:
            sessions = await wmc.GlobalSystemMediaTransportControlsSessionManager.request_async()
            current  = sessions.get_current_session()
            if current:
                await current.try_play_async()
                print("▶  RESUMED (rewind unavailable)")
        except Exception as e2:
            print(f"Fallback resume error: {e2}")


# ── Main loop ─────────────────────────────────────────────────────
def main():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Could not open webcam.")
        return

    last_pause_time   = 0
    last_resume_time  = 0
    was_looking       = True
    paused_by_us      = False
    gaze_buffer       = []
    not_looking_since = None
    running           = True

    def on_quit():
        nonlocal running
        print("Quit hotkey pressed. Stopping...")
        running = False

    keyboard.add_hotkey(QUIT_HOTKEY, on_quit)
    print(f"SmartFace Media Control running in background.")
    print(f"Press {QUIT_HOTKEY} to stop.")

    while running:
        ret, frame = cap.read()
        if not ret:
            break

        img_h, img_w = frame.shape[:2]
        gray  = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        small = cv2.resize(gray, (0, 0), fx=RESIZE_FACTOR, fy=RESIZE_FACTOR)
        faces = detector(small, 0)
        now   = time.time()

        # ── Raw gaze detection ────────────────────────────────────
        if len(faces) > 0:
            face   = faces[0]
            scaled = dlib.rectangle(
                int(face.left()   / RESIZE_FACTOR),
                int(face.top()    / RESIZE_FACTOR),
                int(face.right()  / RESIZE_FACTOR),
                int(face.bottom() / RESIZE_FACTOR)
            )
            landmarks = predictor(gray, scaled)
            yaw       = get_yaw(landmarks, img_w, img_h)
            raw_look  = check_gaze(yaw)
        else:
            raw_look  = False

        # ── Smooth gaze over N frames ─────────────────────────────
        gaze_buffer.append(raw_look)
        if len(gaze_buffer) > BUFFER_SIZE:
            gaze_buffer.pop(0)

        looking = gaze_buffer.count(True) >= int(BUFFER_SIZE * 0.75)

        # ── Track look-away duration ──────────────────────────────
        if not looking:
            if not_looking_since is None:
                not_looking_since = now
        else:
            not_looking_since = None

        looking_away_duration = (now - not_looking_since) if not_looking_since else 0

        # ── Pause / resume logic ──────────────────────────────────
        if not looking:
            if (looking_away_duration >= LOOK_AWAY_TRIGGER
                    and now - last_pause_time >= COOLDOWN_PAUSE
                    and not paused_by_us):
                run_async(pause_media())
                paused_by_us    = True
                last_pause_time = now

        elif not was_looking and looking:
            if paused_by_us and now - last_resume_time >= COOLDOWN_RESUME:
                run_async(resume_media_with_rewind())
                paused_by_us     = False
                last_resume_time = now

        was_looking = looking

    cap.release()
    keyboard.remove_all_hotkeys()
    print("Stopped.")


if __name__ == "__main__":
    main()