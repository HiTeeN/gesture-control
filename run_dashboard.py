"""Launch the gesture control web dashboard."""

import argparse
import threading

from config import get_config, setup_logging
from web.engine import GestureEngine
from web.server import create_app


def main():
    parser = argparse.ArgumentParser(description="Gesture Control Dashboard")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host")
    parser.add_argument("--port", type=int, default=5000, help="Bind port")
    parser.add_argument("--debug", action="store_true", help="Flask debug mode")
    args = parser.parse_args()

    cfg = get_config()
    logger = setup_logging(cfg)
    logger.info("Starting Gesture Control Web Dashboard")

    engine = GestureEngine(cfg)
    app, socketio = create_app(engine)

    engine_thread = threading.Thread(target=engine.run, daemon=True)
    engine_thread.start()

    print(f"[Dashboard] Open http://localhost:{args.port} in your browser")
    socketio.run(app, host=args.host, port=args.port, debug=args.debug, allow_unsafe_werkzeug=True)


if __name__ == "__main__":
    main()
