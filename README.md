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
- [c4_context_container.svg](docs/diagrams/c4_context_container.svg) — C4 Level 1 & 2 Context/Container Diagram (PA2)
- [sequence_data_er.svg](docs/diagrams/sequence_data_er.svg) — Scan Sequence & Metadata-Only PostgreSQL ER Schema (PA2)

---

## PA2 Proof of Concept & Thin End-to-End Setup (`backend/`, `scripts/`, `tests/`)
1. Create and activate virtual environment:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate   # Windows
   pip install -r requirements.txt
   ```
2. Run automated test suite (`14` unit, boundary, PoC, and API E2E tests):
   ```bash
   pytest -v
   ```
3. Run CPU latency & zero-retention PoC benchmark:
   ```bash
   python scripts/poc_benchmark.py
   ```
4. Start the thin FastAPI server:
   ```bash
   uvicorn backend.app:app --reload
   ```

---

## Team Division (Equal 50% / 50%)
- **Aset Syrgabaev:** Dataset splits (`CIFAKE` + `GenImage` unseen test sample + `JPEG Q70` script), baseline vs. `Blur+JPEG` model training, `Grad-CAM` overlay generation, ML evaluation tests.
- **Arlan Kadyr:** `FastAPI` REST backend & upload guardrails, `PostgreSQL` schema, `React + TypeScript` UI, `Docker Compose` + `GitHub Actions` CI, API tests.

## Links
- Issues (`#1–#10`): https://github.com/aset-syrgabaev/veriframe-deepfake-detector/issues
- AI Use Log: [docs/ai-log.md](docs/ai-log.md)
