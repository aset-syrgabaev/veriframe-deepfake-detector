# VeriFrame — Detecting AI-Generated Deepfake Images

- **Course:** Astana IT University (AITU) — CP 2026 Capstone Project (6B06102 Software Engineering, 5 ECTS / 150 hrs per student)
- **Governance:** Course Instructor: Dr. Gulnaz Zunimova (g.zunimova@astanait.edu.kz) | Track: Comprehensive Examination (no external graduation thesis supervisor)

## Team (50% / 50% Equal Split)

- **Aset Syrgabaev (SE-2423, 50%)** — ML Pipeline, Visual Forensics & Evaluation Lead
- **Arlan Kadyr (SE-2423, 50%)** — Client–Server Backend, Accessible Frontend & DevSecOps Lead

## Prior-Work Snapshot

0% pre-existing code, weights, or datasets prior to CP 2026 Week 1 (greenfield project initiated December 2026).

## Architecture Overview

Client–Server Modular Monolith (React + TypeScript SPA -> FastAPI REST API with pluggable `DetectorAdapter` + ONNX Runtime/PyTorch + Grad-CAM explainability -> PostgreSQL metadata store, zero raw-image retention).

## AI Use & Verification Log

- [`docs/ai-log.md`](docs/ai-log.md)
