# PoC plan: asynchronous scan pipeline (fixed before the measurements)

**Component under test:** queue-based scan pipeline (ADR-01, risks R-02 and R-03).
**Technical question:** can FastAPI + RabbitMQ + a CPU PyTorch worker keep the API responsive,
meet the 2.0 s scan target, and lose neither scans nor privacy when a worker is killed mid-job?

| ID | Question | Pass criterion |
|---|---|---|
| P1 | Unloaded end-to-end time (upload to result, with Grad-CAM) | mean <= 2.0 s over 30 images (SC3) |
| P2 | API responsiveness while 20 scans are submitted at once | p95 of `GET /health` <= 200 ms |
| P3 | Upload acceptance during the same burst | p95 of `POST /scans` <= 1.0 s |
| P4 | Worker killed with SIGKILL during a batch of 20 | 20 of 20 scans finish, 0 duplicate results |
| P5 | Privacy after P1-P4 | 0 photo objects left in storage |
| P6 | Repeat upload of the same bytes | answered from cache, no second inference |

**Baseline:** the synchronous endpoint already in the repository (`POST /api/v1/scan`), same machine, same images.
**Input:** generated photo-like JPEG files, 1024x768 (P1 to P6). Not real photos: this PoC measures the pipeline, not accuracy.
**Model:** EfficientNet-B0 with random weights. Latency does not depend on weight values; verdicts are meaningless here.
