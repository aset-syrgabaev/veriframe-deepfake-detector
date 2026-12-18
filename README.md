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
- [architecture.drawio](docs/diagrams/architecture.drawio) — System Architecture Diagram
- [ui_mockup.drawio](docs/diagrams/ui_mockup.drawio) — Early Web App Wireframe
- [schedule.drawio](docs/diagrams/schedule.drawio) — 10-Week Implementation Schedule

---

## Team Division (Equal 50% / 50%)
- **Aset Syrgabaev:** Dataset splits (`CIFAKE` + `GenImage` unseen test sample + `JPEG Q70` script), baseline vs. `Blur+JPEG` model training, `Grad-CAM` overlay generation, ML evaluation tests.
- **Arlan Kadyr:** `FastAPI` REST backend & upload guardrails, `PostgreSQL` schema, `React + TypeScript` UI, `Docker Compose` + `GitHub Actions` CI, API tests.

## Links
- Issues (`#1–#10`): https://github.com/aset-syrgabaev/veriframe-deepfake-detector/issues
- AI Use Log: [docs/ai-log.md](docs/ai-log.md)
