"""Bounded ROCKNIX extraction and short-lived in-memory replay cache. MPL-2.0."""
import json
import os
import subprocess
import threading
import time

VERSION = "2026.12.14.235905"
guard = threading.Lock()
cache = {}
TMP = "/storage/qwer-yt-tmp"


def extract(path, args, timeout, log):
    video = "--no-playlist" in args
    metadata = video and "--dump-single-json" in args
    key = tuple(args)
    with guard:
        now = time.monotonic()
        for k in list(cache):
            if now >= cache[k][0]:
                del cache[k]
        if metadata and key in cache:
            log("metadata cache hit", "YTDLP")
            return subprocess.CompletedProcess([path], 0, cache[key][1], "")
        os.makedirs(TMP, mode=0o700, exist_ok=True)
        limit = 90 if video else min(timeout, 60)
        cmd = ["systemd-run", "--quiet", "--pipe", "--wait", "--collect",
               "--property=MemoryMax=384M", "--property=MemorySwapMax=0",
               "--property=CPUQuota=100%", "--property=TimeoutStopSec=3s",
               "--property=RuntimeMaxSec=%ds" % limit, "--setenv=TMPDIR="+TMP,
               path] + args
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                encoding="utf-8", errors="replace", timeout=limit+12)
        log("extraction %.1fs rc=%d" % (time.monotonic()-now, result.returncode), "YTDLP")
        if metadata and not result.returncode and len(result.stdout) <= 1500000:
            try:
                data = json.loads(result.stdout)
                if data.get("formats") and not data.get("is_live") and not data.get("live_status") == "is_live":
                    if len(cache) >= 2:
                        del cache[next(iter(cache))]
                    cache[key] = (time.monotonic()+180, result.stdout)
            except (ValueError, AttributeError):
                pass
        return result
