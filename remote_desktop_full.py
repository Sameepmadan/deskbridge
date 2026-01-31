import cv2
import mss
import numpy as np
import pyautogui
import socket
import qrcode
import time

from flask import Flask, Response, send_from_directory, request

pyautogui.FAILSAFE = False

app = Flask(__name__)

PASSWORD = "mypc123"

# Stream resolution (lower = less lag)
STREAM_W, STREAM_H = 960, 540


# ================= SCREEN STREAM (MJPEG + REAL CURSOR) =================
def gen_frames():
    sct = mss.mss()
    monitor = sct.monitors[1]

    screen_w, screen_h = pyautogui.size()

    while True:
        img = sct.grab(monitor)
        frame = np.array(img)[:, :, :3]

        # Resize frame
        frame = cv2.resize(frame, (STREAM_W, STREAM_H))

        # ---- DRAW REAL MOUSE CURSOR ----
        mx, my = pyautogui.position()

        cx = int(mx * STREAM_W / screen_w)
        cy = int(my * STREAM_H / screen_h)

        # Cursor: circle + tail
        cv2.circle(frame, (cx, cy), 5, (0, 255, 0), -1)
        cv2.line(frame, (cx, cy), (cx + 10, cy + 10), (0, 255, 0), 2)

        # Encode JPEG
        _, jpeg = cv2.imencode(
            ".jpg",
            frame,
            [int(cv2.IMWRITE_JPEG_QUALITY), 45]
        )

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + jpeg.tobytes()
            + b"\r\n"
        )

        time.sleep(0.04)  # ~25 FPS


# ================= ROUTES =================
@app.route("/")
def index():
    return send_from_directory(".", "web_control.html")


@app.route("/video")
def video():
    return Response(
        gen_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


@app.route("/control", methods=["POST"])
def control():
    data = request.json

    if data.get("password") != PASSWORD:
        return "Unauthorized", 401

    action = data.get("type")

    if action == "move":
        pyautogui.moveRel(data["dx"], data["dy"])

    elif action == "click":
        pyautogui.click()

    elif action == "right_click":
        pyautogui.rightClick()

    elif action == "type":
        pyautogui.write(data.get("text", ""))

    elif action == "backspace":
        pyautogui.press("backspace")

    return "OK"


# ================= MAIN =================
if __name__ == "__main__":
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))
    ip = s.getsockname()[0]
    s.close()

    url = f"http://{ip}:5000"
    qrcode.make(url).save("web_control_qr.png")

    print("Server running at:", url)
    print("QR code saved as web_control_qr.png")

    app.run(host="0.0.0.0", port=5000, threaded=True)
