"""Flask application factory with SocketIO integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit

if TYPE_CHECKING:
    from web.engine import GestureEngine


def create_app(engine: "GestureEngine") -> tuple:
    """Create Flask app + SocketIO, wire up all handlers."""

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config["SECRET_KEY"] = "gesture_control_dashboard"

    socketio = SocketIO(
        app,
        cors_allowed_origins="*",
        async_mode="threading",
    )

    # ---------- HTTP Routes ----------

    @app.route("/")
    def dashboard():
        return render_template("dashboard.html")

    @app.route("/api/state")
    def api_state():
        from web.engine import _to_serializable
        return jsonify(_to_serializable(engine.get_full_state()))

    @app.route("/api/config", methods=["GET"])
    def api_get_config():
        from dataclasses import asdict
        from web.engine import _to_serializable
        with engine._lock:
            return jsonify(_to_serializable(asdict(engine._cfg)))

    @app.route("/api/config", methods=["POST"])
    def api_set_config():
        data = request.get_json()
        ok = engine.apply_full_config(data)
        return jsonify({"success": ok})

    @app.route("/api/cameras", methods=["GET"])
    def api_get_cameras():
        """Scan and return all available camera devices."""
        from main import scan_cameras
        cameras = scan_cameras()
        return jsonify({"cameras": cameras})

    # ---------- SocketIO Handlers ----------

    @socketio.on("connect")
    def handle_connect(auth=None):
        from web.engine import _to_serializable
        emit("state_snapshot", _to_serializable(engine.get_full_state()))

    @socketio.on("request_frame")
    def handle_request_frame(auth=None):
        frame = engine.latest_frame_jpeg
        if frame:
            emit("video_frame", {"image": frame})

    @socketio.on("update_config")
    def handle_update_config(data):
        section = data.get("section")
        field = data.get("field")
        value = data.get("value")
        ok = engine.update_config_field(section, field, value)
        emit("config_updated", {"success": ok, "section": section, "field": field})

    @socketio.on("apply_config")
    def handle_apply_config(data):
        ok = engine.apply_full_config(data)
        emit("config_applied", {"success": ok})

    @socketio.on("action")
    def handle_action(data):
        action_type = data.get("type")
        if action_type == "toggle_hud":
            state = engine.toggle_hud()
            emit("action_result", {"action": "toggle_hud", "state": state})
        elif action_type == "toggle_debug":
            state = engine.toggle_debug()
            emit("action_result", {"action": "toggle_debug", "state": state})
        elif action_type == "toggle_landmarks":
            state = engine.toggle_landmarks()
            emit("action_result", {"action": "toggle_landmarks", "state": state})
        elif action_type == "reset_filter":
            engine.reset_filter()
            emit("action_result", {"action": "reset_filter", "state": True})
        elif action_type == "toggle_fullscreen":
            state = engine.toggle_fullscreen()
            emit("action_result", {"action": "toggle_fullscreen", "state": state})

    # ---------- Background Task: Emit Metrics + Video ----------

    def emit_metrics_loop():
        import time as _time
        from web.engine import _to_serializable

        VIDEO_FPS = 15
        METRICS_FPS = 2

        video_interval = 1.0 / VIDEO_FPS
        metrics_interval = 1.0 / METRICS_FPS

        last_video_time = 0.0
        last_metrics_time = 0.0

        while True:
            now = _time.time()

            if now - last_video_time >= video_interval:
                frame = engine.latest_frame_jpeg
                if frame:
                    socketio.emit("video_frame", {"image": frame})
                last_video_time = now

            if now - last_metrics_time >= metrics_interval:
                metrics = _to_serializable(engine.metrics)
                gesture = _to_serializable(engine.gesture_state)
                status = _to_serializable(engine.controller_status)

                socketio.emit("metrics_update", {
                    "metrics": metrics,
                    "gesture": gesture,
                    "controller": status,
                })
                last_metrics_time = now

            socketio.sleep(0.005)

    socketio.start_background_task(emit_metrics_loop)

    return app, socketio
