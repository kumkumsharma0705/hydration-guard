# 💧 Water Reminder

A smart hydration reminder for Windows that uses your **webcam to verify you actually drink** — it won't dismiss until it sees you raise a bottle or glass to your mouth.

---

## Features

- ⏰ Reminds you every 2 hours (fully configurable)
- 📷 Live webcam preview with face and mouth-region overlay
- 🍶 Detects actual drinking motion — won't close just because your face is visible
- 🔔 Plays a loud beep + sends a Windows desktop notification
- 📊 Progress bar fills as you drink; window auto-closes on success
- ❌ Manual dismiss with `Q` key or close button if needed

---

## Requirements

- **Windows** only (uses `winsound` for audio)
- **Python 3.8+**
- A working **webcam**

---

## Installation

**1. Clone or download the file**

```
waterReminder.py
```

**2. Install dependencies**

```bash
pip install opencv-python numpy plyer Pillow
```

> `tkinter` comes built into Python on Windows — no separate install needed.

---

## Usage

**Run normally** (reminders every 2 hours):

```bash
python waterReminder.py
```

**Quick test mode** (fire a reminder immediately, then every 10 seconds):

Open `waterReminder.py` and change line 12:

```python
INTERVAL_SEC = 10   # change from INTERVAL_HOURS * 3600
```

Then run:

```bash
python waterReminder.py
```

---

## How It Works

When a reminder fires, a popup appears with a live webcam feed. The program:

1. **Detects your face** using OpenCV's Haar cascade classifier
2. **Watches a region** from the middle of your face down past your chin (shown as a yellow box in the preview)
3. **Measures motion** in that region between consecutive frames
4. **Counts sustained drinking frames** — you need ~0.8 seconds of continuous bottle-to-mouth motion for it to register
5. **Auto-closes** with a success message once drinking is confirmed

### What triggers detection

- Raising a bottle, glass, or cup to your mouth
- Any sustained motion near your mouth/chin area for ~0.8 seconds

### What does NOT trigger detection

- Your face simply being visible
- Small head movements or nodding
- Camera noise or minor jitter (motion score must exceed threshold of 22)

---

## Configuration

All settings are at the top of `waterReminder.py`:

| Variable | Default | Description |
|---|---|---|
| `INTERVAL_HOURS` | `2` | Hours between reminders |
| `INTERVAL_SEC` | `INTERVAL_HOURS * 3600` | Override for quick testing (e.g. set to `10`) |
| `NEEDED` (in `_cam_loop`) | `8` | Consecutive detection frames required (~0.8s) |
| Motion threshold (in `detect_drinking`) | `22` | Pixel diff score to count as drinking motion |

---

## Tuning Tips

**Detection triggers too easily** (false positives):
- Raise the motion threshold from `22` → `28–35` in `detect_drinking`
- Increase `NEEDED` from `8` → `12` in `_cam_loop`

**Detection never triggers** (misses real drinking):
- Lower the threshold from `22` → `15–18`
- Decrease `NEEDED` from `8` → `5`
- Make sure you are well-lit and your face is clearly visible to the camera

**Lighting tips:**
- Face a window or lamp — good lighting makes face detection much more reliable
- Avoid strong backlight (sitting with a bright window behind you)

---

## Dismissing the Popup

| Action | Result |
|---|---|
| Raise bottle to mouth for ~0.8s | ✅ Auto-closes with success message |
| Press `Q` | Manual dismiss (no credit) |
| Click the dismiss button | Manual dismiss (no credit) |
| Click ✕ (window close) | Manual dismiss (no credit) |

---

## Troubleshooting

**"No webcam detected"**
Make sure no other app (Teams, Zoom, etc.) is using your camera at the same time.

**Popup appears but webcam feed is black/blank**
The script warms up the camera for 10 frames on start. Wait 1–2 seconds after the popup opens.

**Drinking not detected even when drinking**
- Check lighting — face must be clearly visible
- Hold the bottle/glass in front of your face for a full second
- Watch the yellow box in the preview; your bottle must enter that region
- Try lowering the threshold (see Tuning Tips above)

**Desktop notification doesn't appear**
The notification is optional — the popup and sound will still work. Make sure `plyer` is installed: `pip install plyer`

---

## File Structure

```
waterReminder.py   ← single file, no other files needed
```

---

## License

Free to use and modify for personal use.