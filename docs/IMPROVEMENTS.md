# TrustLens — Improvement backlog

Ordered by value for a real deployment and for an interview demo. Each item says what to do,
why it matters, and how hard it is. Nothing here was implemented; this is a plan.

---

## Tier 1 — Do this next

### 1. Build a labelled pilot set with the customer

- **What:** Label 500 to 1,000 real listings (with images and reviews) for "confirmed fraud",
  "not fraud". Use analyst decisions and seller enforcement records.
- **Why:** Every accuracy claim today is on public review data, not on listings. Without this
  set you cannot measure the combined score.
- **How hard:** Human work plus a small evaluation script. This is the single most valuable item.

### 2. Add an automated test suite

- **What:** pytest with a fixture database, tests for CSV validation, auth, status transitions
  and idempotency, export content, and scoring rules (weights, missing-module rule, bands).
- **Why:** The audit-trail and PDF bugs were found by hand. A suite prevents repeats.
- **How hard:** 1 to 2 days. Start with the scoring engine because it is pure logic.

### 3. Move analysis to a background worker

- **What:** A queue (Celery, RQ, or a simple `BackgroundTasks` plus a job table) and a polling
  endpoint for dataset status. The UI already handles "processing".
- **Why:** A 2,000-listing upload blocks a request for many minutes and can hit proxy timeouts.
- **How hard:** 2 to 3 days.

### 4. Per-account data scoping and roles

- **What:** Add a `tenant_id` to datasets and listings, filter every query by the current user's
  tenant, and add an `admin` and `analyst` role.
- **Why:** Today any logged-in user sees every dataset. That blocks real customers.
- **How hard:** 2 days, mostly query changes plus tests.

### 5. Review-model upgrade with distillation

- **What:** Fine-tune a small transformer (for example DistilBERT or MiniLM) on DIFrauD, then
  distil it into the current fast model, or serve it with ONNX and batching.
- **Why:** F1 67.5% limits the product. A transformer should add several points, and the
  distillation keeps CPU latency low.
- **How hard:** 3 to 5 days including evaluation and model card updates.

---

## Tier 2 — Important for production

### 6. Explainability for the text model in the container

- **What:** Keep the token weights the UI uses, but also show the threshold and the calibrated
  probability band, not just a number.
- **Why:** Analysts ask "how sure are you". A band plus the threshold is easier to defend.
- **How hard:** 0.5 day.

### 7. Image model licence and model registry

- **What:** Replace the CC-BY-NC model with a commercially licensed detector, or train one.
  Add a `models` table with version, hash, metrics and licence, and store the model version on
  each listing.
- **Why:** The current licence blocks commercial use. Storing the version lets you re-score
  old data and compare.
- **How hard:** 2 days plus model sourcing.

### 8. Batched and cached inference

- **What:** Batch ONNX calls where possible, cache by image hash across processes (Redis or a
  small table), and warm the session at startup.
- **Why:** The image model is about one second per image on CPU. Caching the same seller photo
  across listings is common.
- **How hard:** 2 days.

### 9. Detection drift monitoring

- **What:** Log score distributions per week and per category, alert on a shift, and keep a
  small golden set to re-run after any model change.
- **Why:** Sellers adapt. A detector that silently degrades is worse than no detector.
- **How hard:** 2 days.

### 10. Audit export and reviewer workflow

- **What:** Export the audit trail, add assignment and due dates, and a bulk action with a
  confirmation step.
- **Why:** Real teams work queues, not single listings.
- **How hard:** 3 days.

### 11. Security hardening

- **What:** Rotate and require `JWT_SECRET`, add rate limiting on login, add token refresh,
  store the token in an http-only cookie, add CSRF protection, and scan uploads for content type
  by magic bytes.
- **Why:** Basic production hygiene. The current build is a demo.
- **How hard:** 2 days.

### 12. Better CSV ingestion

- **What:** Support streaming parse for large files, accept Excel exports with BOM and locale
  number formats, and allow a listing-only file (no reviews).
- **Why:** Real marketplace exports are messy. Today a listing-only file works, but the parser
  is strict about numbers.
- **How hard:** 1 to 2 days.

---

## Tier 3 — Nice to have

### 13. Seller-level view

Aggregate risk per seller, with history and repeat-offender flags. Sellers are the real unit of
enforcement.

### 14. Image similarity search

Perceptual hashes to find the same product photo reused across sellers. This is often stronger
evidence than the generator score.

### 15. Active learning loop

Send low-confidence cases to analysts first, and feed their decisions back as labels.

### 16. Natural-language summaries

Use a small local language model to write the case summary from the stored reasons. Keep it
grounded in the reason list, not free text.

### 17. Model cards in the UI

The Model Lab already shows metrics. Add training data licence, intended use, and known failure
cases in the same page, so the evidence is one click from the score.

---

## Known issues found during review (not fixed)

1. **Upload is synchronous.** A large dataset can hold the request open for minutes. See item 3.
2. **No data scoping.** Any user sees all datasets. See item 4.
3. **No test suite.** See item 2.
4. **Image model file is 89 MB.** It is under GitHub's 100 MB limit, but the first clone is
   heavy. Git LFS or a download script would help.
5. **`sample_data` genuine reviews come from a public corpus** and mention unrelated products.
   Fine for a synthetic demo, confusing in a live demo. A short "this text is copied on purpose"
   label would remove the confusion.
6. **One seeded admin.** There is no user management.
7. **The score has no ground-truth calibration.** The bands are policy defaults. Validate them
   with the pilot set (item 1).
8. **Process-local image cache.** A restart loses it, and two workers do not share it.
9. **No pagination on the review and account pages** beyond limits; large datasets will truncate
   in the UI.
10. **PDF report is fixed layout.** Long titles can truncate. Check with extreme input before a
    customer demo.
