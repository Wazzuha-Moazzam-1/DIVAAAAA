"""Optional live webcam agent. Heavy imports stay inside this module's runner."""

import os
import tempfile
import time

from .gaze import AdvisoryEvent, GazeMonitor, face_is_looking_away
from .identity import compare_faces
from .phone import ConsecutivePhoneFilter, YoloPhoneDetector
from .screen import ScreenRingBuffer, capture_screen_frame
from .uplink import UplinkError

MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def _load_reference_image(client, cv2):
    try:
        raw = client.fetch_profile_photo()
    except UplinkError:
        return None
    import numpy

    return cv2.imdecode(numpy.frombuffer(raw, dtype=numpy.uint8), cv2.IMREAD_COLOR)


def _upload_event(client, event, screen_buffer):
    """Upload an advisory flag and, when enabled, its bounded screen evidence."""
    response = client.post_event(event.event_type, event.severity, event.details)
    if screen_buffer is None:
        return
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temporary:
        clip_path = temporary.name
    try:
        written_clip = screen_buffer.write_mp4(clip_path)
        if written_clip and 0 < os.path.getsize(clip_path) <= MAX_UPLOAD_BYTES:
            client.post_clip(response["id"], clip_path)
    finally:
        if os.path.exists(clip_path):
            os.unlink(clip_path)


def _monitoring_is_active(client):
    """Keep the camera running through transient network failures only."""
    try:
        return client.monitoring_is_active()
    except UplinkError:
        return True


def run_live(args, client):
    """Run local advisory detectors and upload only minimized, flagged evidence."""
    try:
        import cv2
        import mediapipe as mp
    except ImportError as error:
        raise RuntimeError("Install proctor_agent/requirements-hardware.txt for live monitoring.") from error

    if args.screen_capture and args.screen_fps <= 0:
        raise ValueError("screen-fps must be greater than zero.")
    if args.max_seconds is not None and args.max_seconds <= 0:
        raise ValueError("max-seconds must be greater than zero.")

    capture_source = args.video if args.video else args.camera
    camera = cv2.VideoCapture(capture_source)
    if not camera.isOpened():
        raise RuntimeError("The selected camera or sample video could not be opened.")

    mesh = mp.solutions.face_mesh.FaceMesh(
        static_image_mode=False, max_num_faces=3, refine_landmarks=True,
        min_detection_confidence=0.5, min_tracking_confidence=0.5,
    )
    monitor = GazeMonitor(args.gaze_seconds)
    phone_filter = ConsecutivePhoneFilter(args.phone_confidence, args.phone_frames)
    phone_detector = YoloPhoneDetector() if args.phone_detection else None
    screen_buffer = ScreenRingBuffer(max_frames=args.screen_frames) if args.screen_capture else None
    screen_capture_interval = 1 / args.screen_fps if screen_buffer else None
    next_screen_capture_at = 0.0
    reference_image = _load_reference_image(client, cv2) if args.identity_check else None
    identity_reported = False
    processed_frames = 0
    started_at = time.monotonic()
    next_session_check_at = started_at

    try:
        while (
            (args.max_frames is None or processed_frames < args.max_frames)
            and (args.max_seconds is None or time.monotonic() - started_at < args.max_seconds)
        ):
            now = time.monotonic()
            if now >= next_session_check_at:
                # The server changes the attempt state on submission or expiry.
                # A closed token is the stop signal that releases the webcam.
                if not _monitoring_is_active(client):
                    break
                next_session_check_at = now + 1.0
            success, frame = camera.read()
            if not success:
                break
            processed_frames += 1
            now = time.monotonic()
            # Keep only a short, rate-limited local buffer. It is written only after a flag.
            if screen_buffer and now >= next_screen_capture_at:
                screen_buffer.add(capture_screen_frame())
                next_screen_capture_at = now + screen_capture_interval

            result = mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            faces = list(result.multi_face_landmarks or [])
            looking_away = face_is_looking_away(faces[0].landmark) if len(faces) == 1 else False
            for event in monitor.update(face_count=len(faces), looking_away=looking_away, now=now):
                _upload_event(client, event, screen_buffer)

            if len(faces) == 1 and reference_image is not None and not identity_reported:
                matched, confidence = compare_faces(reference_image, frame, args.identity_threshold)
                if not matched:
                    _upload_event(
                        client,
                        AdvisoryEvent(
                            "ID_MISMATCH", "LOW", {"confidence": confidence, "source": "local-reference"}
                        ),
                        screen_buffer,
                    )
                    identity_reported = True

            if phone_detector:
                event = phone_filter.update(phone_detector.phone_confidences(frame))
                if event:
                    _upload_event(client, event, screen_buffer)
    finally:
        mesh.close()
        camera.release()

    return processed_frames
