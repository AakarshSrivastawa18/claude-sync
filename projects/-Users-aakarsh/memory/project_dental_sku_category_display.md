---
name: dental-sku-category-display
description: "QA bug 'SKUs mapped against categories not displayed': /procedures hard-filters type=PROCEDURE, so consultation-type SKUs (all 5 in CONSULTATION_AND_DIAGNOSIS) never appear in any listing; BE returns 200 with data"
metadata: 
  node_type: memory
  type: project
  originSessionId: ff8cc95f-7fae-41ba-9866-ac5f0eeda085
  modified: 2026-09-07T11:01:41.908Z
---

QA ticket (Sep 2026): "SKUs are mapped against categories, but are not displayed in the app" — attached curl `GET /dental/api/v1/procedures?isPopular=false&page=1&limit=20`.

**Verified (Sep 7 2026, live ES + ArgoCD pod logs Sep 3–7):**
- QA `/procedures` returns 200 with data on every call; `isPopular=false` → 15 SKUs with populated `categories`; `isPopular=true` → 1 SKU (Surgical Tooth Extraction). Logged response bodies exactly match direct queries on QA ES `192.168.1.119:9200` (ES 7.17.11, index `global_catalog_dental_procedures`).
- Index is in sync with catalog: 22 docs = all active catalog DENTAL SKUs; the 4 catalog SKUs absent from ES are all `isActive:false`.
- Root of the visible symptom: `DentalProcedureServiceImpl.applyFilters` unconditionally filters `type=PROCEDURE` (deliberate per code comment). 6 indexed docs are `type=CONSULTATION` and carry category mappings (5× CONSULTATION_AND_DIAGNOSIS, 1× PREVENTIVE_CARE, 1× ORTHODONTICS) → they appear in NO listing response. **CONSULTATION_AND_DIAGNOSIS is the only category with zero procedure SKUs → always renders empty in the app.**
- App (iOS QA) never sends `category=` — only `isPopular=true|false` + `/homepage/categories` + `/filter`; grouping is client-side off each item's `categories` array.

**Why:** whether this is a bug is a product call — BE excludes consultations from the listing by design; catalog maps consultation SKUs to app-visible categories anyway.

**How to apply:** fix options: widen listing type for category browse, OR unmap consultation SKUs from app categories, OR hide zero-procedure categories from `/homepage/categories`. Latent secondary issues: `ProcedureFilterOptions.ID_CATEGORIES="categories"` ≠ listing param `category` (generic FE filter panel would silently no-op); active test SKU `Diag Dental 1783836695821` (6a53301739e3aaf43747d96d) has `categories:[]` in ES. Dental QA log access recipe: [[dental-qa-argocd-baremetal]].
