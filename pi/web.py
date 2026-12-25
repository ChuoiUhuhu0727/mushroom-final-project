"""Flask web server: dashboard page and JSON API."""
import logging

from flask import Flask, jsonify, render_template, request

from vision import MushroomDetector

logging.getLogger("werkzeug").setLevel(logging.ERROR)   # quiet terminal


def check_command(body):
    """Return a clean command, or raise ValueError. Only the agreed commands pass."""
    if not isinstance(body, dict):
        raise ValueError("body must be a JSON object")
    cmd, val = body.get("cmd"), body.get("val")
    is_int = isinstance(val, int) and not isinstance(val, bool)
    if cmd == "mist" and is_int and val in (0, 1):
        return {"cmd": "mist", "val": val}
    if cmd == "fan" and is_int and 0 <= val <= 100:
        return {"cmd": "fan", "val": val}
    if cmd == "mode" and val in ("AUTO", "MANUAL"):
        return {"cmd": "mode", "val": val}
    if cmd == "reset":
        return {"cmd": "reset"}
    raise ValueError("unknown command or bad value")


def create_app(gw):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    detector = MushroomDetector()

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/status")
    def api_status():
        return jsonify(gw.snapshot())

    @app.get("/api/history")
    def api_history():
        minutes = request.args.get("minutes", default=60, type=int)
        return jsonify(gw.storage.history(min(max(minutes, 1), 7 * 24 * 60)))

    @app.get("/api/log")
    def api_log():
        return jsonify(gw.log_since(request.args.get("since", default=0, type=int)))

    @app.post("/api/cmd")
    def api_cmd():
        try:
            command = check_command(request.get_json(silent=True))
        except ValueError as e:
            return jsonify(ok=False, error=str(e)), 400
        error = gw.send_command(command)
        if error:
            return jsonify(ok=False, error=error), 503
        return jsonify(ok=True)

    @app.post("/api/photo")
    def api_photo():                      # the body is the photo itself (JPEG or PNG)
        try:
            result = detector.check(request.get_data())
        except ValueError as e:
            return jsonify(ok=False, error=str(e)), 400
        except Exception as e:            # library or model file missing: the rest keeps working
            gw.log("Vision", f"failed: {e}")
            return jsonify(ok=False, error="photo AI is not installed on this gateway"), 503
        text = f"{'mushroom' if result['mushroom'] else 'no mushroom'}, score {result['score']:.0%}"
        gw.log("Vision", f"{text}, {result['ms']} ms")
        gw.record("photo", text)
        return jsonify(ok=True, **result)

    return app
