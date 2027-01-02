# VeriFrame — Detecting AI-Generated Deepfake Images

Capstone Project (`SE-2423`, Astana IT University)  
**Team:** Aset Syrgabaev (`SE-2423`, 50%) & Arlan Kadyr (`SE-2423`, 50%)  
**Instructor:** Gulnaz Zunimova  
**Task Board:** https://github.com/users/aset-syrgabaev/projects/1

---

## Project Overview

VeriFrame is a self-hostable client–server web application for screening static images (`JPG`, `PNG`, `WebP <= 10 MB`) to check whether they look real or AI-generated, while showing **Grad-CAM visual heatmaps** and deleting temporary uploaded image files right after scanning.

### Planned Technical Stack
- **Frontend:** React 18 + TypeScript (Vite) — JWT login, image upload dropzone, Original vs. Grad-CAM overlay preview, personal scan history table.
- **Backend:** Python 3.11 + FastAPI — auth endpoints, upload format/size validation (Pillow), PyTorch detector + Grad-CAM generation, immediate temporary file deletion.
- **Database:** PostgreSQL 16 — stores user accounts and anonymized scan history (`filename`, `verdict`, `confidence`, `timestamp`).
- **ML Pipeline:** Fair comparison between a clean **ResNet-50 baseline** and an improved **EfficientNet-B0 with Blur + JPEG augmentations** trained on **CIFAKE** (`120k` images) and evaluated on compressed (`JPEG Q70`) and held-out **GenImage** (`~2k` unseen Midjourney/ADM) splits.
- **DevOps & Tests:** Docker Compose (`web`, `api`, `db`) + GitHub Actions (`pytest`).

---

## Planned Diagrams (`docs/diagrams/`)
- [architecture.drawio](docs/diagrams/architecture.drawio) — System Architecture Diagram (PA1)
- [ui_mockup.drawio](docs/diagrams/ui_mockup.drawio) — Early Web App Wireframe (PA1)
- [schedule.drawio](docs/diagrams/schedule.drawio) — 10-Week Implementation Schedule (PA1)
- [docs/diagrams/pa2/](docs/diagrams/pa2/) — current PA2 diagrams (context, containers, scan sequence, data model, schedule)
- Superseded monolith version: [c4_context_container.svg](docs/diagrams/c4_context_container.svg) — C4 Level 1 & 2 Context/Container Diagram (PA2)
- Superseded: [sequence_data_er.svg](docs/diagrams/sequence_data_er.svg) — Scan Sequence & Metadata-Only PostgreSQL ER Schema (PA2)

---

## PA2 Proof of Concept: asynchronous scan pipeline
Scans run in the background: API -> RabbitMQ -> AI detector worker. Plan: `docs/poc/PLAN.md`, results: `docs/poc/results.json`.

```bash
python -m venv .venv
.venv\Scripts\activate              # Windows; Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d                 # PostgreSQL, RabbitMQ, Redis, MinIO (ports on 127.0.0.1 only)
pytest -v                            # 27 tests; pipeline tests are skipped if the services are down
python scripts/poc_pipeline.py       # 3 to 5 minutes, rewrites docs/poc/results.json
```

Run the application by hand (two terminals, set `JWT_SECRET` to 32+ characters in the first):
```bash
uvicorn backend.pipeline.api:app     # API docs: http://127.0.0.1:8000/docs
python -m backend.pipeline.worker    # AI detector
```

The model has random weights until PB-04 and PB-06 are done, so verdicts are meaningless for now.
`backend/app.py` and `scripts/poc_benchmark.py` are the earlier synchronous version, kept as the PoC baseline.

---

## Team Division (Equal 50% / 50%)
- **Aset Syrgabaev:** Dataset splits (`CIFAKE` + `GenImage` unseen test sample + `JPEG Q70` script), baseline vs. `Blur+JPEG` model training, `Grad-CAM` overlay generation, ML evaluation tests.
- **Arlan Kadyr:** `FastAPI` REST backend & upload guardrails, `PostgreSQL` schema, `React + TypeScript` UI, `Docker Compose` + `GitHub Actions` CI, API tests.

## Links
- Issues (`#1–#10`): https://github.com/aset-syrgabaev/veriframe-deepfake-detector/issues
- AI Use Log: [docs/ai-log.md](docs/ai-log.md)
