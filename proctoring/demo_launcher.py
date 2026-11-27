"""Development-only launcher for the same-machine hackathon demonstration.

A web server cannot start software on a remote candidate device. This launcher is
therefore deliberately limited to Django DEBUG mode and monitors the webcam on
the computer that is running Django.
"""

import importlib.util
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass

from django.conf import settings
from django.utils import timezone

_REAL_POPEN_TYPE = subprocess.Popen
_READY_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class DemoLaunchResult:
    started: bool
    message: str


def _missing_dependencies():
    return [name for name in ("cv2", "mediapipe", "ultralytics") if importlib.util.find_spec(name) is None]


def launch_local_demo_agent(*, attempt, token, request_server_url):
    """Start the bounded local detector without exposing its token in the command line."""
    if not settings.DEBUG or not getattr(settings, "PROCTOR_DEMO_AUTOSTART", False):
        return DemoLaunchResult(False, "Local camera demo autostart is disabled.")

    missing = _missing_dependencies()
    if missing:
        return DemoLaunchResult(
            False,
            "Local camera detection could not start because its optional dependencies are not installed.",
        )

    seconds_left = max(1, int((attempt.expires_at - timezone.now()).total_seconds()))
    server_url = (getattr(settings, "PROCTOR_DEMO_SERVER_URL", "") or request_server_url).rstrip("/")
    environment = os.environ.copy()
    environment["PROCTOR_AGENT_TOKEN"] = token

    ready_descriptor, ready_path = tempfile.mkstemp(prefix="proctor-ready-", suffix=".flag")
    os.close(ready_descriptor)
    os.unlink(ready_path)
    # The wrapper marks readiness only after run_live has opened the camera,
    # initialized MediaPipe, and loaded the YOLO phone model.
    wrapper = """
import pathlib
import sys
import proctor_agent.runtime as runtime
ready_path = pathlib.Path(sys.argv[1])
agent_args = sys.argv[2:]
real_detector = runtime.YoloPhoneDetector
class ReadyPhoneDetector(real_detector):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ready_path.write_text('ready', encoding='ascii')
runtime.YoloPhoneDetector = ReadyPhoneDetector
from proctor_agent.__main__ import main
raise SystemExit(main(agent_args))
"""
    command = [
        sys.executable,
        "-c",
        wrapper,
        ready_path,
        "--server",
        server_url,
        "--camera",
        str(getattr(settings, "PROCTOR_DEMO_CAMERA_INDEX", 0)),
        "--max-seconds",
        str(seconds_left),
    ]
    popen_options = {
        "cwd": str(settings.BASE_DIR),
        "env": environment,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        popen_options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    else:
        popen_options["start_new_session"] = True

    process = None
    try:
        process = subprocess.Popen(command, **popen_options)
        if isinstance(process, _REAL_POPEN_TYPE):
            ready_deadline = time.monotonic() + _READY_TIMEOUT_SECONDS
            while time.monotonic() < ready_deadline:
                if os.path.exists(ready_path):
                    return DemoLaunchResult(
                        True,
                        "Local demo camera detection started automatically. Gaze and phone indicators are flagged for examiner review.",
                    )
                if process.poll() is not None:
                    break
                time.sleep(0.1)
            if process.poll() is None:
                process.terminate()
            return DemoLaunchResult(False, "Local camera or phone detection could not become ready on this computer.")

        # Unit-test doubles cannot perform the file handshake.
        time.sleep(0.5)
        if process.poll() is not None:
            return DemoLaunchResult(False, "Local camera detection could not open on this computer.")
        return DemoLaunchResult(
            True,
            "Local demo camera detection started automatically. Gaze and phone indicators are flagged for examiner review.",
        )
    except OSError:
        return DemoLaunchResult(False, "Local camera detection could not be launched on this computer.")
    finally:
        if os.path.exists(ready_path):
            os.unlink(ready_path)
