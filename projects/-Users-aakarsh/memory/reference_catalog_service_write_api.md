---
name: catalog-service-write-api
description: "Catalog/Global-SKU service (OnsurityTechnologies/catalog-service) — how to read/update doctor data (about, education) via PUT /api/v1/skus/:id"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 74204267-98c6-4254-a88a-cca377bf5631
  modified: 2026-08-31T13:33:58.977Z
---

The "Global SKU" / catalog service the doctor-consultation-service calls is **OnsurityTechnologies/catalog-service** (Node/Express + MongoDB; no local clone — read it via `gh api`). QA base: `https://catalog.qa.onsurity.org`.

- Doctor profile read: `GET /api/v1/doctors/{skuId}/profile` (skuId = SKU Mongo ObjectId, NOT doctorId).
- Doctor fields like `about` and `education` live on the DOCTOR SKU's detail record. Update with `PUT /api/v1/skus/{skuId}` body `{"detail": {"about": "...", "education": [{"degree","college","year"}]}}` — detail record is auto-updated (docs/api.md). QA accepted this without auth (verified 2026-08-31).
- Full API reference: `docs/api.md` in the repo (POST/PUT for skus, providers, partners, specialties, symptoms, mappings, product-masters).
- Field mapping into DC responses: catalog `about` → DC `desc`; catalog `education[]` → DC `educations[]` with `degree` → `school`, `college` → `college` (DoctorService.mapToDoctorProfile).
- DC service listing quirks: `/api/v1/providers/{id}/doctors` is ES-backed (empty unless listing index synced); speciality filter needs the code (e.g. `GENERAL_PHYSICIAN`), not `GENERAL`; gateway path is `gateway.qa.onsurity.org/dc/...`, direct is `dc.qa.onsurity.org/api/v1/...` (not `/api/providers`).
