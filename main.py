import cv2
import mediapipe as mp
import numpy as np
import asyncio
import time
import threading
import keyboard
import winrt.windows.media.control as wmc

import warnings
warnings.filterwarnings("ignore", category=UserWarning)

# ── Config ────────────────────────────────────────────────────────
YAW_THRESHOLD     = 15        # degrees left/right before "looking away"
BUFFER_SIZE       = 15        # frames to smooth gaze (higher = more stable)
LOOK_AWAY_TRIGGER = 0.5       # seconds looking away before pausing
COOLDOWN_PAUSE    = 2.0       # seconds between pause actions
COOLDOWN_RESUME   = 0.5       # seconds between resume actions
REWIND_SECONDS    = 3         # seconds to rewind on resume
SHOW_WINDOW       = True      # set False to run headless
QUIT_HOTKEY       = "ctrl+shift+q"


# ── MediaPipe setup ───────────────────────────────────────────────
mp_face_mesh = mp.solutions.face_mesh
face_mesh    = mp_face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
)

# Indices for the 6-point pose estimation subset (same anatomical points as before)
# nose tip, chin, left eye corner, right eye corner, left mouth, right mouth
POSE_INDICES = [1, 152, 263, 33, 287, 57]

MODEL_POINTS = np.array([
    ( 0.0,    0.0,    0.0),      # nose tip
    ( 0.0,  -330.0,  -65.0),     # chin
    (-165.0,  170.0, -135.0),    # left eye corner
    ( 165.0,  170.0, -135.0),    # right eye corner
    (-150.0, -150.0, -125.0),    # left mouth corner
    ( 150.0, -150.0, -125.0),    # right mouth corner
], dtype=np.float64)


# ── Gaze detection ────────────────────────────────────────────────
def get_head_pose(landmarks, img_w, img_h):
    """Returns (yaw_deg) from MediaPipe face landmarks."""
    image_points = np.array([
        (landmarks[i].x * img_w, landmarks[i].y * img_h)
        for i in POSE_INDICES
    ], dtype=np.float64)

    cam_matrix = np.array([
        [img_w, 0,     img_w / 2],
        [0,     img_w, img_h / 2],
        [0,     0,     1        ]
    ], dtype=np.float64)

    success, rvec, _ = cv2.solvePnP(
        MODEL_POINTS, image_points, cam_matrix,
        np.zeros((4, 1)), flags=cv2.SOLVEPNP_ITERATIVE
    )
    if not success:
        return None, None

    rmat, _ = cv2.Rodrigues(rvec)
    yaw_deg   = np.degrees(np.arctan2(rmat[1][0], rmat[0][0]))
    np.sqrt(rmat[2][1]**2 + rmat[2][2]**2)
    return yaw_deg


def check_gaze(yaw):
    if yaw is None:
        return False
    return abs(yaw) <= YAW_THRESHOLD


# ── Overlay drawing ───────────────────────────────────────────────
def draw_overlay(frame, looking, paused_by_us, yaw=None, landmarks=None, img_w=640, img_h=480):

    # Draw landmark dots for the 6 pose points
    if landmarks is not None:
        for i in POSE_INDICES:
            x = int(landmarks[i].x * img_w)
            y = int(landmarks[i].y * img_h)
            cv2.circle(frame, (x, y), 4, (255, 200, 0), -1)

        # Draw face mesh contour (subtle)
        from mediapipe.framework.formats import landmark_pb2
        mp_drawing        = mp.solutions.drawing_utils
        mp_drawing_styles = mp.solutions.drawing_styles
        landmark_list = landmark_pb2.NormalizedLandmarkList(landmark=[
            landmark_pb2.NormalizedLandmark(x=lm.x, y=lm.y, z=lm.z)
            for lm in landmarks
        ])
        mp_drawing.draw_landmarks(
            frame,
            landmark_list,
            mp_face_mesh.FACEMESH_CONTOURS,
            landmark_drawing_spec=None,
            connection_drawing_spec=mp_drawing_styles
                .get_default_face_mesh_contours_style(),
        )

    # ── Status banner ─────────────────────────────────────────────
    status_text  = "LOOKING" if looking else "LOOKING AWAY"
    banner_color = (0, 200, 70) if looking else (30, 50, 220)

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (img_w, 52), (15, 15, 15), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    cv2.circle(frame, (22, 26), 10, banner_color, -1)
    cv2.putText(frame, status_text,
                (42, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.85,
                banner_color, 2, cv2.LINE_AA)

    # Media state (top-right)
    media_text  = "PAUSED" if paused_by_us else "PLAYING"
    media_color = (100, 100, 230) if paused_by_us else (200, 200, 200)
    (tw, _), _ = cv2.getTextSize(media_text, cv2.FONT_HERSHEY_SIMPLEX, 0.65, 1)
    cv2.putText(frame, media_text,
                (img_w - tw - 12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.65,
                media_color, 1, cv2.LINE_AA)

    # Yaw (bottom-left)
    if yaw is not None:
        cv2.putText(frame, f"Yaw: {yaw:+.1f}",
                    (10, img_h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (180, 180, 180), 1, cv2.LINE_AA)

    # Threshold zone lines
    cx     = img_w // 2
    zone_w = int(img_w * YAW_THRESHOLD / 90)
    cy     = img_h // 2
    cv2.line(frame, (cx - zone_w, 55), (cx - zone_w, img_h - 30), (70, 70, 70), 1)
    cv2.line(frame, (cx + zone_w, 55), (cx + zone_w, img_h - 30), (70, 70, 70), 1)

    # Quit hint (bottom-right)
    hint = f"Quit: {QUIT_HOTKEY}"
    (hw, _), _ = cv2.getTextSize(hint, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
    cv2.putText(frame, hint,
                (img_w - hw - 8, img_h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                (90, 90, 90), 1, cv2.LINE_AA)

    return frame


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
    print(f"SmartFace Media Control running.")
    print(f"Press {QUIT_HOTKEY} to stop.")

    while running:
        ret, frame = cap.read()
        if not ret:
            break

        img_h, img_w = frame.shape[:2]
        # MediaPipe expects RGB
        rgb    = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = face_mesh.process(rgb)
        now    = time.time()

        # ── Raw gaze detection ────────────────────────────────────
        yaw = None
        landmarks_list = None

        if result.multi_face_landmarks:
            landmarks_list = result.multi_face_landmarks[0].landmark
            yaw     = get_head_pose(landmarks_list, img_w, img_h)
            raw_look       = check_gaze(yaw)
        else:
            raw_look = False  # no face detected = not looking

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

        # ── Camera window ─────────────────────────────────────────
        if SHOW_WINDOW:
            display = draw_overlay(
                frame.copy(), looking, paused_by_us,
                yaw=yaw,
                landmarks=landmarks_list,
                img_w=img_w, img_h=img_h,
            )
            cv2.imshow("SmartFace - Gaze Monitor", display)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                running = False

    cap.release()
    face_mesh.close()
    cv2.destroyAllWindows()
    keyboard.remove_all_hotkeys()
    print("Stopped.")


if __name__ == "__main__":
    main()