"""Measure the asynchronous pipeline against docs/poc/PLAN.md.

    python scripts/poc_pipeline.py            # needs the services from compose.yml
Starts its own API and worker processes and writes docs/poc/results.json.
"""

from __future__ import annotations

import io
import json
import os
import platform
import statistics
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("JWT_SECRET", "poc-only-secret-with-at-least-32-characters")
os.environ["SCAN_QUEUE"] = f"poc_{uuid.uuid4().hex[:8]}"

from backend.pipeline import config, stores  # noqa: E402

V1, V2 = "http://127.0.0.1:8101", "http://127.0.0.1:8102"


def photo(seed: int) -> bytes:
    """A photo-like 1024x768 JPEG: smooth shapes plus sensor-style noise."""
    rng = np.random.default_rng(seed + time.time_ns())
    small = Image.fromarray(rng.integers(0, 256, (12, 16, 3), np.uint8))
    base = np.asarray(small.resize((1024, 768), Image.Resampling.BICUBIC), np.float32)
    pixels = np.clip(base + rng.normal(0, 8, base.shape), 0, 255).astype(np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, "JPEG", quality=88)
    return buffer.getvalue()


def start(args: list[str], **env: str) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-m", *args], cwd=ROOT, env={**os.environ, **env},
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait_http(url: str) -> None:
    for _ in range(120):
        try:
            if httpx.get(url + "/health").status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.5)
    raise RuntimeError(f"{url} did not start")


def wait_workers(count: int) -> None:
    for _ in range(240):
        connection, channel = stores.open_channel()
        ready = channel.queue_declare(config.SCAN_QUEUE, passive=True).method.consumer_count
        connection.close()
        if ready == count:
            return
        time.sleep(0.25)
    raise RuntimeError("workers did not start")


def p95(values: list[float]) -> float:
    return float(np.percentile(values, 95))


class V2Client:
    def __init__(self) -> None:
        self.http = httpx.Client(base_url=V2, timeout=120, limits=httpx.Limits(max_connections=60))
        body = {"email": f"{uuid.uuid4().hex}@example.com", "password": "poc-password-1"}
        self.http.post("/api/v2/auth/register", json=body).raise_for_status()
        token = self.http.post("/api/v2/auth/login", json=body).json()["access_token"]
        self.http.headers["Authorization"] = f"Bearer {token}"

    def upload(self, data: bytes) -> tuple[int, str]:
        r = self.http.post("/api/v2/scans", files={"file": ("p.jpg", data, "image/jpeg")})
        r.raise_for_status()
        return r.status_code, r.json()["scan_id"]

    def wait(self, scan_id: str, poll_s: float = 0.05) -> dict:
        while True:
            scan = self.http.get(f"/api/v2/scans/{scan_id}").json()
            if scan["status"] in {"done", "failed"}:
                return scan
            time.sleep(poll_s)


def v1_client() -> httpx.Client:
    http = httpx.Client(base_url=V1, timeout=120, limits=httpx.Limits(max_connections=60))
    body = {"email": "analyst@astanait.edu.kz", "password": "veriframe2026"}
    token = http.post("/api/v1/auth/login", json=body).json()["access_token"]
    http.headers["Authorization"] = f"Bearer {token}"
    return http


def sequential(scan, count: int = 30) -> dict:
    times = []
    for i in range(count):
        data = photo(i)
        begin = time.perf_counter()
        scan(data)
        times.append(time.perf_counter() - begin)
    return {"n": count, "mean_s": round(statistics.mean(times), 3), "p95_s": round(p95(times), 3),
            "max_s": round(max(times), 3)}


def burst(base: str, submit, finish, count: int = 20, repeats: int = 3) -> dict:
    """Submit `count` scans at once while another client keeps calling /health; pool the repeats."""
    health, stop = [], threading.Event()

    def probe() -> None:
        with httpx.Client(timeout=120) as http:
            while not stop.is_set():
                begin = time.perf_counter()
                http.get(base + "/health")
                health.append(time.perf_counter() - begin)
                time.sleep(0.02)

    prober = threading.Thread(target=probe)
    prober.start()

    def one(data: bytes) -> tuple[float, float]:
        t0 = time.perf_counter()
        handle = submit(data)
        accepted = time.perf_counter() - t0
        finish(handle)
        return accepted, time.perf_counter() - t0

    rows, totals = [], []
    for _ in range(repeats):
        photos = [photo(i) for i in range(count)]
        begin = time.perf_counter()
        with ThreadPoolExecutor(count) as pool:
            rows += pool.map(one, photos)
        totals.append(time.perf_counter() - begin)
    total = statistics.median(totals)
    stop.set()
    prober.join()
    return {"n": count, "repeats": repeats, "health_p95_ms": round(p95(health) * 1000, 1),
            "health_max_ms": round(max(health) * 1000, 1), "health_samples": len(health),
            "accept_p95_s": round(p95([r[0] for r in rows]), 3),
            "result_p95_s": round(p95([r[1] for r in rows]), 3),
            "batch_median_s": round(total, 2), "scans_per_s": round(count / total, 2)}


def kill_test(client: V2Client, count: int = 20) -> dict:
    """SIGKILL the only worker while it holds a job, then start a new one."""
    victim = start(["backend.pipeline.worker"], POC_EXTRA_WORK_SECONDS="0.5")
    wait_workers(1)
    ids = [client.upload(photo(i))[1] for i in range(count)]
    count_by = "SELECT count(*) n FROM scans WHERE id = ANY(%s) AND status = %s"
    with stores.connect_db() as db:
        db.autocommit = True
        done_before = held = 0
        while not (done_before >= 3 and held == 1):  # kill only while a job is really held
            done_before = db.execute(count_by, (ids, "done")).fetchone()["n"]
            held = db.execute(count_by, (ids, "processing")).fetchone()["n"]
    victim.kill()  # SIGKILL on Linux and macOS, TerminateProcess on Windows
    victim.wait()
    replacement = start(["backend.pipeline.worker"])
    final = [client.wait(i)["status"] for i in ids]
    with stores.connect_db() as db:
        row = db.execute("""SELECT count(*) results, count(DISTINCT scan_id) scans FROM scan_results
                            WHERE scan_id = ANY(%s)""", (ids,)).fetchone()
        retried = db.execute("SELECT count(*) n FROM scans WHERE id = ANY(%s) AND attempts > 1",
                             (ids,)).fetchone()["n"]
    replacement.terminate()
    replacement.wait()
    return {"submitted": count, "in_progress_at_kill": held, "done_at_kill": done_before,
            "finished": final.count("done"), "results": row["results"], "scans_with_result": row["scans"],
            "retried": retried}


def cache_test(client: V2Client) -> dict:
    data = photo(1)
    client.wait(client.upload(data)[1])
    begin = time.perf_counter()
    code, scan_id = client.upload(data)
    scan = client.wait(scan_id)
    return {"http": code, "from_cache": scan["from_cache"],
            "ms": round((time.perf_counter() - begin) * 1000, 1)}


def main() -> None:
    out: dict = {"machine": {"cpus": os.cpu_count(), "platform": platform.platform(),
                             "python": platform.python_version()}}
    stores.init_schema()
    photos = stores.PhotoStore()
    procs = []
    try:
        v1 = start(["uvicorn", "backend.app:app", "--port", "8101"])
        procs.append(v1)
        wait_http(V1)
        http = v1_client()

        def v1_scan(data: bytes) -> None:
            http.post("/api/v1/scan", files={"file": ("p.jpg", data, "image/jpeg")}).raise_for_status()

        v1_scan(photo(0))  # warm-up, not measured
        out["sync_baseline"] = {"unloaded": sequential(v1_scan),
                                "burst": burst(V1, v1_scan, lambda _: None)}
        v1.terminate()
        v1.wait()

        procs.append(start(["uvicorn", "backend.pipeline.api:app", "--port", "8102"]))
        wait_http(V2)
        client = V2Client()
        # (workers, torch threads per worker, client polling interval in the burst)
        for count, threads, poll in ((1, 2, 0.05), (1, 2, 0.5), (1, 1, 0.5), (2, 1, 0.5)):
            workers = [start(["backend.pipeline.worker"], OMP_NUM_THREADS=str(threads))
                       for _ in range(count)]
            procs += workers
            wait_workers(count)
            for _ in range(2 * count):
                client.wait(client.upload(photo(0))[1])  # warm-up
            result = {"unloaded": sequential(lambda d: client.wait(client.upload(d)[1])),
                      "burst": burst(V2, lambda d: client.upload(d)[1],
                                     lambda i, poll=poll: client.wait(i, poll))}
            if "cache" not in out:
                out["cache"] = cache_test(client)
            out[f"async_{count}w_{threads}t_poll{int(poll * 1000)}ms"] = result
            for w in workers:
                w.terminate()
                w.wait()
            wait_workers(0)
        runs = [kill_test(client) for _ in range(5)]
        out["worker_kill"] = {"runs": len(runs), **{k: sum(r[k] for r in runs) for k in runs[0]}}
        time.sleep(1)
        out["photos_left"] = photos.count()
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
        connection, channel = stores.open_channel()
        channel.queue_delete(config.SCAN_QUEUE)
        connection.close()

    one, kill = out["async_1w_2t_poll50ms"], out["worker_kill"]
    out["criteria"] = {
        "P1": one["unloaded"]["mean_s"] <= 2.0,
        "P2": one["burst"]["health_p95_ms"] <= 200,
        "P3": one["burst"]["accept_p95_s"] <= 1.0,
        "P4": kill["finished"] == kill["submitted"] == kill["results"] == kill["scans_with_result"],
        "P5": out["photos_left"] == 0,
        "P6": out["cache"]["http"] == 200 and out["cache"]["from_cache"],
    }
    (ROOT / "docs/poc/results.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
