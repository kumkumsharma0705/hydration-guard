import time
import winsound
import threading
import tkinter as tk
from tkinter import ttk
import cv2
import numpy as np
from plyer import notification

# ── Settings ──────────────────────────────────────────────────────────────────
INTERVAL_HOURS = 2
INTERVAL_SEC   = INTERVAL_HOURS * 3600   # set to e.g. 10 to test quickly
# ──────────────────────────────────────────────────────────────────────────────


# ─── SOUND ────────────────────────────────────────────────────────────────────
def play_sound():
    """Play Windows built-in alert + loud repeating beeps."""
    winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    time.sleep(0.6)
    for _ in range(5):
        winsound.Beep(1200, 600)
        time.sleep(0.15)


def send_toast():
    try:
        notification.notify(
            title="💧 DRINK WATER NOW",
            message="Raise your bottle to your mouth — webcam is watching!",
            app_name="Water Reminder",
            timeout=15,
        )
    except Exception:
        pass


# ─── WEBCAM DETECTION ─────────────────────────────────────────────────────────
FACE_CASCADE = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

def get_face(gray):
    """Return (x,y,w,h) of largest face or None."""
    faces = FACE_CASCADE.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80)
    )
    if len(faces) == 0:
        return None
    return max(faces, key=lambda f: f[2] * f[3])


def detect_drinking(frames_buffer, face_box):
    """
    Detects drinking by checking motion in the mouth+chin area.

    Key design decisions:
    - Lower threshold (22) so real drinking motion registers easily
    - Wider ROI so bottle entering from side/above is caught
    - Ratio guard removed — too strict when body also moves while drinking
    - Overall motion guard kept but lowered so small sips aren't missed
    """
    if len(frames_buffer) < 2 or face_box is None:
        return False

    f1 = frames_buffer[-2]
    f2 = frames_buffer[-1]

    fx, fy, fw, fh = face_box
    h_img = f1.shape[0]
    w_img = f1.shape[1]

    # ── Guard: require at least a little motion anywhere in the frame ──
    # Keeps it from triggering on pure noise/camera flicker, but low
    # enough (2.0) that a gentle sip still passes.
    full_diff  = cv2.absdiff(f1, f2)
    full_score = np.mean(full_diff)
    if full_score < 2.0:
        return False

    # ── Mouth + chin ROI ──
    # Start from middle of the face (40% down) and extend well below chin.
    # Made wider (±60% of face width) so bottle coming from the side is caught.
    mouth_y1 = max(0,      fy + int(fh * 0.40))
    mouth_y2 = min(h_img,  fy + fh + int(fh * 0.7))
    mouth_x1 = max(0,      fx - int(fw * 0.6))
    mouth_x2 = min(w_img,  fx + fw + int(fw * 0.6))

    roi1 = f1[mouth_y1:mouth_y2, mouth_x1:mouth_x2]
    roi2 = f2[mouth_y1:mouth_y2, mouth_x1:mouth_x2]

    if roi1.size == 0 or roi2.size == 0:
        return False

    mouth_diff  = cv2.absdiff(roi1, roi2)
    mouth_score = np.mean(mouth_diff)

    # Threshold 22: low enough to catch real drinking, high enough to
    # ignore micro-jitter and normal head stillness.
    if mouth_score >= 22:
        return True

    return False


# ─── POPUP ────────────────────────────────────────────────────────────────────
class WaterPopup:


    def __init__(self):
        self.running      = True
        self.frames_buf   = []   # last 2 full frames
        self.last_face    = None

        self.root = tk.Tk()
        self.root.title("💧 Water Reminder")
        self.root.configure(bg="#0b1e2d")
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)

        W, H = 560, 540
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{W}x{H}+{(sw-W)//2}+{(sh-H)//2}")

        bg = "#0b1e2d"

        # ── Header ──
        tk.Label(self.root, text="💧  Time to Drink Water!",
                 font=("Segoe UI", 18, "bold"), fg="#4fc3f7", bg=bg
                 ).pack(pady=(16, 2))

        tk.Label(self.root,
                 text="Raise your bottle / glass to your mouth.\nWebcam preview below shows what is being scanned.",
                 font=("Segoe UI", 10), fg="#78909c", bg=bg, justify="center"
                 ).pack()

        # ── Live webcam canvas ──
        self.cam_canvas = tk.Canvas(self.root, width=320, height=240,
                                    bg="#000", highlightthickness=2,
                                    highlightbackground="#1e3a50")
        self.cam_canvas.pack(pady=10)

        # ── Status label ──
        self.status_var = tk.StringVar(value="⏳  Starting webcam…")
        tk.Label(self.root, textvariable=self.status_var,
                 font=("Segoe UI", 11, "bold"), fg="#4db6ac", bg=bg
                 ).pack(pady=4)

        # ── Detection detail bar ──
        self.det_var = tk.StringVar(value="")
        tk.Label(self.root, textvariable=self.det_var,
                 font=("Segoe UI", 9), fg="#546e7a", bg=bg
                 ).pack()

        # ── Dismiss button ──
        btn = tk.Button(self.root,
                        text="  Press Q or click here to dismiss manually  ",
                        font=("Segoe UI", 9), fg="#546e7a", bg="#112233",
                        relief="flat", bd=0, cursor="hand2",
                        command=lambda: self.close("manual"))
        btn.pack(pady=(12, 0))

        self.root.bind("<q>", lambda e: self.close("manual"))
        self.root.bind("<Q>", lambda e: self.close("manual"))
        self.root.protocol("WM_DELETE_WINDOW", lambda: self.close("manual"))

        self.cam_thread = threading.Thread(target=self._cam_loop, daemon=True)
        self.cam_thread.start()

    # ── Webcam loop ──
    def _cam_loop(self):
        cap = cv2.VideoCapture(0)

        if not cap.isOpened():
            self.root.after(0, lambda: self.status_var.set(
                "⚠️  No webcam detected — press Q to dismiss"))
            return

        # Warm up camera
        for _ in range(10):
            cap.read()

        self.root.after(0, lambda: self.status_var.set(
            "📷  Webcam active — raise your bottle to your mouth…"))

        consec = 0
        NEEDED = 8    # ~0.8 s of sustained gesture — firm but reachable

        while self.running:
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.05)
                continue

            frame = cv2.flip(frame, 1)
            small = cv2.resize(frame, (320, 240))

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (5, 5), 0)

            face = get_face(gray)
            if face is not None:
                self.last_face = face

            self.frames_buf.append(frame.copy())
            if len(self.frames_buf) > 2:
                self.frames_buf.pop(0)

            drinking = detect_drinking(self.frames_buf, self.last_face)

            if drinking:
                consec += 1
            else:
                # Only subtract every 3 non-drinking frames so brief pauses
                # mid-sip don't wipe out all progress instantly.
                if consec > 0:
                    consec = max(0, consec - 1) if (consec % 3 == 0) else consec

            # ── Annotate preview ──
            disp = small.copy()

            if self.last_face is not None:
                fx, fy, fw, fh = self.last_face
                sx = frame.shape[1] / 320
                sy = frame.shape[0] / 240
                pfx = int(fx / sx); pfy = int(fy / sy)
                pfw = int(fw / sx); pfh = int(fh / sy)

                # Face box
                color = (0, 255, 100) if drinking else (100, 200, 255)
                cv2.rectangle(disp, (pfx, pfy), (pfx+pfw, pfy+pfh), color, 2)

                # Mouth ROI box (yellow) — matches detection region
                mouth_py1 = pfy + int(pfh * 0.40)
                mouth_py2 = pfy + pfh + int(pfh * 0.7)
                mouth_px1 = pfx - int(pfw * 0.6)
                mouth_px2 = pfx + pfw + int(pfw * 0.6)
                cv2.rectangle(disp,
                              (max(0, mouth_px1), max(0, mouth_py1)),
                              (min(319, mouth_px2), min(239, mouth_py2)),
                              (0, 220, 255), 1)

            if drinking:
                cv2.putText(disp, "MOTION DETECTED!", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 120), 2)

            # Progress bar
            bar_pct = min(consec / NEEDED, 1.0)
            bar_w   = int(300 * bar_pct)
            cv2.rectangle(disp, (10, 225), (310, 238), (30, 60, 80), -1)
            cv2.rectangle(disp, (10, 225), (10 + bar_w, 238), (0, 220, 140), -1)

            self._update_canvas(disp, consec, NEEDED, face is not None)

            if consec >= NEEDED:
                cap.release()
                self.root.after(0, lambda: self.close("detected"))
                return

            time.sleep(0.1)

        cap.release()

    def _update_canvas(self, bgr_frame, consec, needed, face_found):
        def _draw():
            if not self.running:
                return
            try:
                from PIL import Image, ImageTk
                rgb   = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
                img   = Image.fromarray(rgb)
                photo = ImageTk.PhotoImage(img)
                self.cam_canvas.create_image(0, 0, anchor="nw", image=photo)
                self.cam_canvas.image = photo
            except ImportError:
                pass

            pct = int((consec / needed) * 100)
            face_str = "✅" if face_found else "scanning…"
            self.det_var.set(
                f"Face: {face_str}  |  Drinking progress: {pct}%  "
                f"({'🍶 Keep going!' if consec > 0 else 'waiting…'})"
            )

        self.root.after(0, _draw)

    def close(self, reason):
        self.running = False
        if reason == "detected":
            self.status_var.set("✅  Great job drinking water! 💧")
            self.det_var.set("Window closing…")
            self.root.update()
            time.sleep(1.5)
        self.root.destroy()

    def show(self):
        self.root.mainloop()


# ─── MAIN ─────────────────────────────────────────────────────────────────────
def show_reminder():
    threading.Thread(target=play_sound, daemon=True).start()
    threading.Thread(target=send_toast,  daemon=True).start()
    WaterPopup().show()


def main():
    print("=" * 58)
    print("  💧 Water Reminder  (Fixed drinking detection)")
    print(f"  Reminders every {INTERVAL_HOURS} hour(s).")
    print("  TIP: change INTERVAL_SEC = 10 at top to test quickly.")
    print("  Ctrl+C to quit.")
    print("=" * 58)

    print("\n[Test] Firing reminder now…")
    show_reminder()

    while True:
        nxt = time.strftime("%H:%M:%S", time.localtime(time.time() + INTERVAL_SEC))
        print(f"\n[Waiting] Next reminder at {nxt}")
        time.sleep(INTERVAL_SEC)
        print("[Reminder] Time to drink water!")
        show_reminder()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n💧 Water Reminder stopped. Stay hydrated!")