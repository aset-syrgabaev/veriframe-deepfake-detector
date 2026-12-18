# AI Use and Source Verification Log

- **Project:** Detecting AI-Generated Deepfake Images (VeriFrame)
- **Course:** Astana IT University (AITU) — CP 2026 Capstone Project (6B06102 Software Engineering, 5 ECTS / 150 hrs per student)
- **Course Instructor:** Dr. Gulnaz Zunimova (g.zunimova@astanait.edu.kz) — Comprehensive Examination track
- **Team (50% / 50% Equal Split):** Aset Syrgabaev (`SE-2423`, 50%) & Arlan Kadyr (`SE-2423`, 50%)

## Verification & Integrity Rules

- All external DOIs, URLs, specification versions, and published benchmark metrics are live-verified from primary pages before inclusion.
- Undisclosed or paywall/bot-gated vendor metrics (e.g., undisclosed internal benchmark accuracies, gated PDF statistics, or Entrust Cloudflare-gated pages) are explicitly recorded as `unknown` or `gated`.
- **Zero fabricated experimental results:** 0% pre-existing models, datasets, or experimental metrics are claimed prior to Week 1–2 execution.

## Log Entries (Week 1–2)

| ID | Date | Owner(s) | Activity & AI Assistance Scope | Verification / Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **AI-01** | 2026-12 | Aset Syrgabaev & Arlan Kadyr (50/50) | Capstone scope definition, greenfield prior-work audit, and 50/50 equal role split framing (ML/Forensics vs. Backend/Frontend/DevSecOps). | Reviewed and approved by both team members; reflected in `README.md` and PA1 charter. |
| **AI-02** | 2026-12 | Aset Syrgabaev & Arlan Kadyr (50/50) | Live primary-source browser verification of literature, standards, vendor APIs, and fraud reports: Wang et al. (CVPR 2020), Ojha et al. (arXiv:2302.10174), GenImage (arXiv:2306.08571), FaceForensics++ (arXiv:1901.08971), CIFAKE (arXiv:2303.14126; IEEE DOI gated), C2PA v2.5 spec, Reality Defender RealAPI/docs, Hive AI docs, Regula Deepfake Trends 2024, Sumsub 2025 Fraud Report, Biometric Update / Entrust summary (Entrust direct 403), and FinCEN `FIN-2024-Alert004`. | All URLs, HTTP statuses, exact titles, dataset scales, and figures recorded verbatim; gated/404 links documented accurately. |
| **AI-03** | 2026-12 | Aset Syrgabaev & Arlan Kadyr (50/50) | Architecture & stack trade-off analysis referencing Richards & Ford (Ch. 2, 4–5, 18) for Client–Server Modular Monolith (`React + TypeScript` SPA, `FastAPI` + `DetectorAdapter`, `ONNX Runtime/PyTorch`, `PostgreSQL`), plus governance alignment to the Comprehensive Examination track. | Confirmed zero raw-image retention policy and modular `DetectorAdapter` boundary; no external thesis supervisor assumed. |
| **AI-04** | 2026-12 | Aset Syrgabaev & Arlan Kadyr (50/50) | Project Charter & PA1 formatting, citation cross-checking, and consistency verification against live repository artifacts. | Verified all citations and task IDs (`T-01`–`T-10`) match GitHub issues and `README.md`. |
