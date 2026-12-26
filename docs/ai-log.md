# AI Use Log — VeriFrame (`Detecting AI-Generated Deepfake Images`)

- **Course:** Capstone Project (`SE-2423`, Astana IT University)
- **Instructor:** Gulnaz Zunimova
- **Team:** Aset Syrgabaev (50%), Arlan Kadyr (50%)
- **Repository:** https://github.com/aset-syrgabaev/veriframe-deepfake-detector
- **Task Board:** https://github.com/users/aset-syrgabaev/projects/1

---

## 1. Recorded Prompts & How AI Output Was Used

| Date | Tool Used | Summary of Prompt / Task | Affected Parts | Human Review & Verification |
|---|---|---|---|---|
| Dec 2026 | AI Writing & Coding Assistant | Help organize Project Charter and PA1 headings cleanly according to the Moodle rubric (`10 + 15 + 5` pts) and improve English clarity. | Section structure and grammar across Project Charter & PA1 report. | Both authors edited the prose into plain engineering language and removed overly complex or unnecessary scope items (`ONNX`, gated datasets) so the 10-week plan stays realistic. |
| Dec 2026 | AI Research Assistant | Summarize abstracts and key numbers from the 5 selected works (`Wang et al. 2020`, `Ojha et al. 2023`, `GenImage 2023`, `FaceForensics++ 2019`, `Reality Defender / Hive / C2PA`). | Related Work comparison criteria (`C1–C5`) and reference list. | Checked every paper URL, DOI, table figure (`GenImage Table 2`), and vendor pricing/rate limit against the primary pages; private SaaS internals remain marked `unknown`. |
| Dec 2026 | Manual Diagramming Tools (Non-AI) | Built report visuals directly in **Datawrapper** (`Fig. 1`) and **diagrams.net** (`Fig. 2–4`) and stored `.drawio` files in `docs/diagrams/`. | Figures 1–4 in PA1 and Project Charter. | Created, verified, and exported directly by the team on live web platforms without AI-generated chart artwork. |
| Dec 25, 2026 | AI Coding & Documentation Assistant | Drafted PA2 SRS/Backlog/Risk tables, C4/Sequence SVG diagrams, FastAPI upload guard (`backend/upload_guard.py`), `EfficientNet-B0 + Grad-CAM` PoC (`backend/detector_poc.py`), and `pytest` suite (`tests/`). | PA2 report structure, `backend/`, `scripts/poc_benchmark.py`, `tests/`, `docs/diagrams/*.svg`. | Both team members reviewed all requirements, ran `pytest -v` (14 passed) and `scripts/poc_benchmark.py` (mean 235.65 ms CPU, 0 temp leaks) locally, and verified all standards/formulas. |
| Dec 26, 2026 | Claude (Anthropic) | Prompt (translated): "Do this assignment, prepare the report and the presentation", with the assignment file, the PA1 report and the team's C4 container diagram. | PA2 report and slides; `backend/pipeline/`, `tests/test_pipeline.py`, `tests/test_upload_bomb.py`, pixel limit in `backend/upload_guard.py`, `scripts/poc_pipeline.py`, `compose.yml`, `docs/poc/`, `docs/diagrams/pa2/`. | TO FILL IN BY THE TEAM: who ran and checked what, and when. The PoC in `docs/poc/results.json` was run by Claude in a cloud container with an S3 emulator instead of MinIO. |

---

## 2. Integrity Rules Checked Before Submission
1. **No fabricated benchmark results:** Model training (`ResNet-50` baseline vs. `Blur+JPEG EfficientNet-B0`) starts in Weeks 4–6; no future accuracy metrics are claimed in PA1.
2. **All private commercial internals marked `unknown`:** Closed vendor training datasets, calibration metrics, and compressed error decay are never guessed.
3. **Equal team authorship:** Both team members reviewed every section, live link, and GitHub issue (`#1–#10`) before submitting.
