"""Main entry point: orchestrates tracker, filter, controller, keyboard, calibration. Debug HUD included."""

from __future__ import annotations

import glob
import time
import cv2
import numpy as np

from config import get_config, setup_logging
from tracker import VisionTracker
from controller import InputController, Mode
from keyboard import VirtualKeyboard
from calibration import Calibrator, CalibrationStage
from gestures import GestureType
from overlay import draw_hud, draw_gesture_feedback, draw_calibration_overlay, \
    draw_debug_dot, draw_debug_trail, draw_gesture_state_label


def scan_cameras() -> list[dict]:
    """Scan /dev/video* devices using sysfs names + OpenCV probe."""
    import os
    import io
    import contextlib
    devices = []
    for path in sorted(glob.glob("/dev/video*")):
        name = path.split("/")[-1]
        dev_name = _read_device_name(name)
        if not dev_name:
            continue
        is_droidcam = "droidcam" in dev_name.lower() or "android" in dev_name.lower()
        dev_info = {
            "device": path,
            "name": f"DroidCam ({name})" if is_droidcam else dev_name,
            "width": 640,
            "height": 480,
            "fps": 30.0,
        }
        try:
            f = io.StringIO()
            with contextlib.redirect_stderr(f):
                cap = cv2.VideoCapture(path)
                if cap.isOpened():
                    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    fps = cap.get(cv2.CAP_PROP_FPS)
                    if w > 0:
                        dev_info["width"] = w
                    if h > 0:
                        dev_info["height"] = h
                    if fps > 0:
                        dev_info["fps"] = round(fps, 1)
                cap.release()
        except Exception:
            pass
        devices.append(dev_info)
    return devices


def _read_device_name(dev: str) -> str:
    """Read device name from /sys/class/video4linux/."""
    try:
        with open(f"/sys/class/video4linux/{dev}/name", "r") as f:
            return f.read().strip()
    except Exception:
        return ""


def main() -> None:
    # Setup logging
    cfg = get_config()
    logger = setup_logging(cfg)
    logger.info("Starting Gesture Control")

    tracker = VisionTracker()
    controller = InputController()
    keyboard = VirtualKeyboard(controller)
    calibrator = Calibrator(cfg)

    show_hud = True
    show_debug = False
    frame_count = 0

    print("[Main] Starting gesture control...")
    print("  Controls:")
    print("    q / ESC  - Quit")
    print("    h        - Toggle HUD")
    print("    d        - Toggle debug overlay (landmarks, ROI)")
    print("    r        - Reset OneEuro filter")
    print("    c        - Start ROI calibration")
    print("    C        - Start screen calibration (Shift+C)")
    print("    x        - Clear calibration")
    print("    b        - Toggle background subtraction")

    try:
        tracker.start()
    except RuntimeError as e:
        logger.error(f"Failed to initialize: {e}")
        return

    try:
        while True:
            try:
                loop_start = time.perf_counter()

                # 1) Read frame
                ret, frame = tracker.read_frame()
                if not ret or frame is None:
                    logger.warning("Frame read failed, retrying...")
                    time.sleep(0.01)
                    continue

                # 2) Process vision
                data = tracker.process(frame)

                # 3) Filter index fingertip
                index_tip_smoothed = None
                if data['index_tip_roi'] is not None:
                    t = time.perf_counter()
                    ix, iy = data['index_tip_roi']
                    index_tip_smoothed = tracker.filter(ix, iy, t)

                # 4) DEBUG: Draw visualization elements
                frame = draw_debug_dot(frame, data, (100, 149, 237))
                frame = draw_debug_trail(frame, data, max_points=5, alpha=0.3)

                # 5) Update controller (mouse/keyboard/gestures)
                screen_pos = controller.update(
                    index_tip_roi=index_tip_smoothed,
                    pinch_distances=data['pinch_distances'],
                    landmarks=data['landmarks'],
                    hand_detected=data['hand_detected'],
                    timestamp=time.perf_counter(),
                )

                # 6) Update keyboard hover
                keyboard.update_hover(screen_pos[0], screen_pos[1])

                # 7) Process pinch for keyboard
                left_pinch = data['pinch_distances'].get('left_click', 1.0)
                keyboard.process_pinch(left_pinch <= cfg.gestures.pinch_click_threshold)

                # 8) Handle calibration input
                if calibrator.is_active:
                    pass

                # 9) Draw debug overlay
                if show_debug:
                    frame = tracker.draw_debug(frame, data)

                # 10) Draw keyboard overlay
                frame = keyboard.draw(frame)

                # 11) Draw gesture feedback
                gesture_state = controller.recognizer.current
                if gesture_state.type != GestureType.NONE and gesture_state.type != GestureType.POINT:
                    frame = draw_gesture_feedback(frame, gesture_state.type, screen_pos, gesture_state.metadata)

                # 12) Draw calibration overlay
                if calibrator.is_active:
                    roi_corners = calibrator.get_roi_corners()
                    screen_corners = calibrator.get_screen_corners()
                    current_pt = len(roi_corners) if calibrator.stage in Calibrator.ROI_STAGES else len(screen_corners)
                    frame = draw_calibration_overlay(
                        frame,
                        calibrator.stage,
                        roi_corners,
                        screen_corners,
                        current_pt,
                    )

                # 13) Draw HUD
                if show_hud:
                    draw_hud(
                        frame,
                        data,
                        controller.get_status(),
                        gesture_state,
                        keyboard.hovered_key.label if keyboard.hovered_key else None,
                        calibrator.stage if calibrator.is_active else None,
                    )
                    # Add gesture state label
                    frame = draw_gesture_state_label(
                        frame, controller, gesture_state, (255, 255, 255)
                    )

                # 14) Display
                cv2.imshow("Gesture Control", frame)

                # 15) Key handling
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):  # q to quit
                    break
                elif key == ord('h'):
                    show_hud = not show_hud
                elif key == ord('d'):
                    show_debug = not show_debug
                elif key == ord('r'):
                    tracker.reset_filter()
                    logger.info("Filter reset")
                elif key == ord('c'):
                    if calibrator.is_active:
                        calibrator.cancel()
                        logger.info("Calibration cancelled")
                    else:
                        calibrator.start_roi_calibration()
                        logger.info("Started ROI calibration - click 4 corners of interaction area")
                elif key == ord('C'):  # Shift+C
                    if calibrator.is_active:
                        calibrator.cancel()
                        logger.info("Calibration cancelled")
                    else:
                        calibrator.start_screen_calibration()
                        logger.info("Started screen calibration - tap 4 screen corners")
                elif key == ord('x'):
                    calibrator.clear_calibration()
                    tracker.homography = None
                    tracker.update_roi()
                    logger.info("Calibration cleared")
                elif key == ord('b'):
                    cfg.preprocessing.enable_bg_subtraction = not cfg.preprocessing.enable_bg_subtraction
                    logger.info(f"Background subtraction: {'ON' if cfg.preprocessing.enable_bg_subtraction else 'OFF'}")

                # Handle calibration clicks (mouse position in camera frame)
                if calibrator.stage in Calibrator.ROI_STAGES and data['landmarks'] is not None:
                    lms = data['landmarks']
                    h, w = frame.shape[:2]
                    idx_tip = lms[8]
                    cam_x = int(idx_tip[0] * w)
                    cam_y = int(idx_tip[1] * h)
                    # Auto-advance on pinch (thumb-index)
                    if left_pinch <= cfg.gestures.pinch_click_threshold:
                        calibrator.on_camera_click(cam_x, cam_y)
                        tracker.update_roi()
                        logger.info(f"ROI corner {len(calibrator.get_roi_corners())}/4 set")

                # For screen calibration, use actual mouse position
                elif calibrator.stage in Calibrator.SCREEN_STAGES:
                    # Use physical mouse position (not gesture-controlled)
                    mouse_pos = controller._mouse.position
                    # Auto-advance on pinch
                    if left_pinch <= cfg.gestures.pinch_click_threshold:
                        calibrator.on_screen_tap(int(mouse_pos[0]), int(mouse_pos[1]))
                        logger.info(f"Screen corner {len(calibrator.get_screen_corners())}/4 set")
                        if calibrator.stage == CalibrationStage.COMPLETE:
                            # Update tracker with new homography
                            tracker.homography = calibrator.get_homography()
                            logger.info("Calibration complete! Homography applied.")

                frame_count += 1
            except Exception as e:
                logger.error(f"Loop error: {e}")
                import traceback
                traceback.print_exc()
                time.sleep(0.1)

    except KeyboardInterrupt:
        logger.info("Interrupted")
    finally:
        tracker.stop()
        cv2.destroyAllWindows()
        logger.info("Stopped.")


if __name__ == "__main__":
    main()