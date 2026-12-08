"""HappyWan REST client for Python 3.9+. All amounts are USD."""
import json
import math
import mimetypes
import os
import random
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib import error, parse, request

RESOLUTIONS = ("480p", "720p", "1080p")
RATIOS = ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "adaptive")
BASE = "https://api.beatapi.io"


def estimate_cost(resolution, output_seconds, reference_seconds=0):
    """Round output time and combined reference video time separately."""
    rates = dict(zip(RESOLUTIONS, map(Decimal, ("0.0353", "0.0706", "0.1412"))))
    if resolution not in rates or not 0 < output_seconds <= 45 or not 0 <= reference_seconds <= 45:
        raise ValueError("Invalid resolution or billable time")
    return rates[resolution] * (math.ceil(output_seconds) + math.ceil(reference_seconds))


def build_payload(prompt, **options):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Supply a prompt of 1–20000 characters")
    limits = {"images": 2, "reference_images": 50, "reference_videos": 10, "reference_audios": 10}
    for field, limit in limits.items():
        if field in options:
            urls = options[field]
            if not isinstance(urls, list) or not 1 <= len(urls) <= limit:
                raise ValueError("Invalid number of inputs for " + field)
            for url in urls:
                parsed = parse.urlsplit(url) if isinstance(url, str) else None
                if not parsed or parsed.scheme != "https" or not parsed.hostname:
                    raise ValueError("Use public HTTPS URLs for " + field)
    videos = options.get("reference_videos")
    images = options.get("reference_images")
    audios = options.get("reference_audios")
    if options.get("images") and (images or videos or audios):
        raise ValueError("Frames cannot be combined with references")
    if audios and not (images or videos):
        raise ValueError("Audio needs a reference image or video")
    mode = options.get("task_type", "auto")
    ratio = options.get("aspect_ratio")
    if mode not in ("auto", "reference", "edit", "extend"):
        raise ValueError("Unknown task type")
    if mode == "reference" and not (images or videos):
        raise ValueError("Reference mode needs reference inputs")
    if mode in ("edit", "extend") and (not videos or ratio not in (None, "adaptive")):
        raise ValueError("Edit and extend require a video and its native aspect ratio")
    if ratio is not None and (ratio not in RATIOS or (ratio == "adaptive" and not videos)):
        raise ValueError("Invalid aspect ratio for this input")
    if options.get("resolution", "720p") not in RESOLUTIONS:
        raise ValueError("Unsupported resolution")
    if "duration" in options:
        d = options["duration"]
        if type(d) is not int or (d != -1 if mode == "edit" else not 4 <= d <= 45):
            raise ValueError("Invalid duration for this operation")
    if "seed" in options and (type(options["seed"]) is not int or not 0 <= options["seed"] <= 2147483647):
        raise ValueError("Seed outside allowed range")
    if "generate_audio" in options and type(options["generate_audio"]) is not bool:
        raise ValueError("generate_audio must be a boolean")
    return {**options, "model": "happywan", "prompt": prompt}


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _retry_seconds(value, fallback):
    if value:
        try:
            return max(0, int(value))
        except ValueError:
            try:
                return max(0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
            except (ValueError, TypeError, OverflowError):
                pass
    return fallback


class HappyWanClient:
    def __init__(self, api_key=None):
        self.key = api_key or os.environ.get("BEATAPI_API_KEY")
        self.opener = request.build_opener(_NoRedirect)

    def _request(self, path, body=None, headers=None, timeout=30):
        if not self.key:
            raise ValueError("Set BEATAPI_API_KEY")
        req = request.Request(BASE + path, data=body, headers={
            **(headers or {}), "Authorization": "Bearer " + self.key,
        })
        with self.opener.open(req, timeout=timeout) as response:
            return json.load(response)["data"]

    def submit(self, prompt, *, idempotency_key=None, **options):
        payload = build_payload(prompt, **options)
        return self._request("/v1/videos/tasks", json.dumps(payload).encode(), {
            "Content-Type": "application/json", "Idempotency-Key": idempotency_key or str(uuid.uuid4()),
        })

    def upload_file(self, path):
        path = Path(path)
        boundary = uuid.uuid4().hex
        filename = parse.quote(path.name)
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        prefix = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"'
                  f'\r\nContent-Type: {mime}\r\n\r\n').encode()
        body = prefix + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        return self._request("/v1/files", body, {"Content-Type": "multipart/form-data; boundary=" + boundary})["url"]

    def get_task(self, task_id, timeout=30):
        if not isinstance(task_id, str) or not task_id or not all(c.isalnum() or c in "_-" for c in task_id):
            raise ValueError("Invalid task ID")
        return self._request("/v1/tasks/" + parse.quote(task_id, safe=""), timeout=timeout)

    def wait_for_task(self, task_id, timeout=1800):
        deadline = time.monotonic() + timeout
        backoff = 1
        while time.monotonic() < deadline:
            try:
                task = self.get_task(task_id, max(0.001, min(30, deadline - time.monotonic())))
                if task["status"] == "succeeded":
                    return task
                if task["status"] == "failed":
                    raise RuntimeError("HappyWan task failed: " + str(task.get("error_code") or "unknown"))
                delay = task.get("poll_after_seconds", 8)
                backoff = 1
            except error.HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504):
                    raise
                delay = _retry_seconds(exc.headers.get("Retry-After"), backoff)
                exc.close()
                backoff = min(30, 2 * backoff)
            time.sleep(max(0, min(deadline - time.monotonic(), delay + random.uniform(0, 0.22))))
        raise TimeoutError("Polling timed out; resume with task ID " + task_id)
