# TrustLens

TrustLens is an e-commerce content authenticity and fraud-risk MVP. You upload a marketplace
dataset (CSV plus product images). Three analysis modules score each listing. A trust engine
combines the module scores into one risk score, with reasons you can audit. An analyst can
investigate a flagged listing and mark it reviewed, cleared, or escalated.

Every number in the product comes from a local model or a documented rule. Nothing is
hard-coded per listing.

## Documentation

- [docs/USER_GUIDE.md](docs/USER_GUIDE.md) — start the app, upload data, investigate, export, demo script.
- [docs/INTERVIEW_GUIDE.md](docs/INTERVIEW_GUIDE.md) — how to explain the project and the models.
- [docs/IMPROVEMENTS.md](docs/IMPROVEMENTS.md) — the next work, with priorities.

---

## 1. Quick start

Requirements: Python 3.11+ and Node 20+ (tested with Python 3.14 and Node 22). You need no
database install; `run_local.py` starts its own PostgreSQL.

The built frontend is not stored in git, so build it once before the first start:

```bash
cd TrustLens/frontend
npm install
npm run build          # creates frontend/dist
```

Then start the backend:

```bash
cd TrustLens/backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt  # macOS / Linux

.venv/Scripts/python.exe run_local.py
```

Open http://127.0.0.1:8000.

`run_local.py` does three things:

1. Starts an **embedded PostgreSQL 18** server in `backend/.pgdata` (no database install).
2. Creates the tables and the admin user.
3. Seeds the sample dataset (48 listings) on the first run only, then starts FastAPI and
   serves the built frontend from `frontend/dist`.

Demo login:

| Field | Value |
| --- | --- |
| Email | `admin@trustlens.local` |
| Password | `TrustLens#2026` |

Change `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and `JWT_SECRET` before any real deployment.

### Use a normal PostgreSQL server instead

Set `DATABASE_URL` and run uvicorn. `run_local.py` skips the embedded server when
`DATABASE_URL` is set.

```bash
export DATABASE_URL="postgresql+psycopg://trustlens:trustlens@localhost:5432/trustlens"
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Rebuild the frontend

Use the same commands as above. Restart the backend after a build so it mounts the new assets.

For UI work you can run the Vite dev server on port 5173; CORS for that origin is already
allowed. If `frontend/dist` is missing, the API root returns a short JSON message with the
build command instead of the app.

---

## 2. Configuration

Settings live in `backend/app/config.py` and load from `backend/.env` (optional).

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://trustlens:trustlens@localhost:5432/trustlens` | Database connection |
| `JWT_SECRET` | development value | Token signing key |
| `JWT_EXPIRE_MINUTES` | `720` | Session length |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` / `ADMIN_NAME` | `admin@trustlens.local` / `TrustLens#2026` / Maya Chen | Seeded admin |
| `SEED_SAMPLE_DATA` | `true` | Seed the sample dataset when the database is empty |
| `STORAGE_DIR` | `backend/storage` | Uploaded images |
| `MAX_UPLOAD_MB` | `20` | CSV size limit |
| `MAX_IMAGE_MB` | `15` | Size limit per image |
| `MAX_LISTINGS_PER_DATASET` | `2000` | Row limit |
| `PORT` / `TRUSTLENS_PORT` | `8000` | Server port |

---

## 3. Dataset format

One row per review. Listings repeat on every row that has a review. A listing with no
reviews still gets one row, with the review columns empty.

```csv
listing_id,product_title,category,price,seller_id,image_file,review_id,reviewer_id,reviewer_name,rating,review_text,review_timestamp,verified_purchase
LST-2001,Everyday Canvas Tote,Bags,39.00,SL-301,tote.jpg,REV-3001,R-5001,Jordan A.,5,Sturdy bag with room for a laptop.,2026-11-04T14:30:00Z,yes
```

| Column | Required | Notes |
| --- | --- | --- |
| `listing_id` | yes | Unique listing key, max 64 chars |
| `product_title` | yes | |
| `category` | no | |
| `price` | no | Number, at least 0 |
| `seller_id` | no | |
| `image_file` | no | File name of an uploaded image for this listing |
| `review_id` | no | Unique review key |
| `reviewer_id` | yes when the row has a review | Account that wrote the review |
| `reviewer_name` | no | |
| `rating` | no | 1 to 5 |
| `review_text` | no | |
| `review_timestamp` | no | ISO 8601 |
| `verified_purchase` | no | `yes` / `no` |

The upload dialog also shows a template download at `/api/datasets/template.csv`.
Validation errors come back per row and per column, and the dataset is rejected before any
analysis runs. Images are matched to listings by file name. If an image is missing, the
listing is marked "image signal missing" and the image module keeps its weight and adds 0
points (weights are never redistributed).

The sample dataset is in `sample_data/marketplace_sample.csv` with images in
`sample_data/images/`.

---

## 4. Models and rules

### 4.1 Synthetic image detection (Computer Vision)

- Model: **SMOGY AI-image detector**, a Swin Transformer exported to int8 ONNX
  (`onnx-community/SMOGY-Ai-images-detector-ONNX`), 224x224 RGB, two logits
  (`0 = artificial`, `1 = human`).
- Runtime: `onnxruntime`, CPU, about one second per image.
- Output: `ai_probability` = softmax probability of the "artificial" class, plus a signal
  band (strong >= 0.80, elevated >= 0.60, inconclusive floor 0.35).
- Context checks (not a second classifier): Error Level Analysis, blockwise noise residual
  variation, highlight clipping ratio, EXIF presence.
- Upstream reported metrics (not re-measured by TrustLens): in-domain accuracy 98.2%,
  out-of-domain accuracy 90.8% (DALL-E), 83.3% (Flux), 75.6% (Imagen), 87.5% (SD).
- License: **CC-BY-NC-4.0**, non-commercial only. Replace the model before commercial use.

### 4.2 Review fraud detection (NLP)

Trained locally by `backend/app/ml/train_review_model.py`; the artifact is committed.

- Data: DIFrauD `product_reviews` (MIT), 16,776 train / 2,097 validation / 2,098 test.
- Features: TF-IDF word 1-2 grams (45k features) plus TF-IDF character 3-5 grams inside
  word boundaries (45k features).
- Model: Logistic Regression, `C=0.5`, `class_weight=balanced`, `liblinear`.
- Decision threshold: 0.47, chosen on validation as the best F1 with precision >= 0.65.

Test set results (threshold 0.47):

| Metric | Value |
| --- | --- |
| Accuracy | 66.2% |
| Precision | 65.1% |
| Recall | 70.1% |
| F1 | 67.5% |
| ROC-AUC | 0.728 |
| PR-AUC | 0.726 |
| Calibration error (ECE) | 0.026 |

Confusion matrix: 653 TN, 395 FP, 314 FN, 736 TP. The model metadata, per-split metrics, and
top weighted tokens are in `backend/app/ml/artifacts/review_model_meta.json`, and the Model
Lab page shows them in the app.

The score is a probability that the text resembles labelled deceptive reviews. It is not proof
of intent, and DIFrauD labels carry some noise.

### 4.3 Bot and coordination detection (behavioural ML)

- **Isolation Forest** (300 trees) over 9 features per reviewer: review count, reviews per
  day, rating variance, share of 5-star reviews, text length and its variance, verified
  purchase rate, listing spread, and burstiness.
- **MinHash + LSH** near-duplicate text detection to group copied reviews.
- **Co-review bursts**: several accounts reviewing the same listing within 30 minutes.
- A coordinated campaign needs repeated text **and** burst co-review on at least 2 listings,
  with at least 3 accounts. The outward behaviour score is 60 for flagged accounts, scaled
  by the strength of the signals.
- Output: per-account anomaly score, bot score, flags, and campaign records with member
  accounts.

### 4.4 Trust intelligence engine

Listing risk score (0 to 100):

```
risk = 0.30 * image_score + 0.40 * review_score + 0.30 * behaviour_score
```

- Module scores are 0-100, derived from model probabilities (review) and anomaly strength.
- A missing module keeps its weight and adds 0. Weights are never redistributed, so absent
  evidence lowers confidence instead of inflating the score.
- Every listing stores `module_scores`, `reasons` (title, detail, severity, evidence), and an
  `evidence_confidence` value. The detail page shows all of them.

| Band | Score | Priority |
| --- | --- | --- |
| Critical | >= 75 | P1 |
| High | 55 - 74.9 | P2 |
| Medium | 30 - 54.9 | P3 |
| Low | < 30 | P4 |

Seeded sample result: 5 Critical, 12 High, 6 Medium, 25 Low; 17 suspicious listings,
75 flagged reviews, 12 coordinated accounts, mean risk 43.6.

---

## 5. Application

- **Login** — email and password, JWT in a bearer token, 12-hour session.
- **Overview** — KPI cards, risk distribution, module contribution, top flagged listings,
  campaign summary, review/account counts.
- **Listings** — filter by risk band and status, search, sort, paginate.
- **Listing detail** — image with forensic panel and auxiliary metrics, per-module scores
  with reasons, review evidence with highlighted tokens, behaviour and campaign context,
  investigation note, and status actions (reviewed, cleared, escalated, reopen). Every
  change writes an audit entry.
- **Reviews** — flagged reviews with suspicion score, duplicate group, and signals.
- **Accounts** — reviewer behaviour scores, campaign membership, generated identities.
- **Datasets** — upload CSV and images, validate, run the engines, download CSV and PDF.
- **Model Lab** — model cards, thresholds, metrics, and scoring rules read from the backend.

Export endpoints: `listings.csv`, `reviews.csv`, and a one-page PDF brief
(`/api/datasets/{id}/export/report.pdf`).

API documentation: http://127.0.0.1:8000/api/docs. Health: `/api/health`.

---

## 6. Project layout

```
TrustLens/
  backend/
    app/
      main.py            FastAPI app, routers, SPA serving
      config.py           settings
      models.py           SQLAlchemy tables
      seed.py             admin user + sample dataset
      routers/            auth, datasets, listings, models
      services/           ingest, analysis pipeline, queries, PDF report
      ml/
        image_detector.py     SMOGY ONNX inference + forensics
        review_detector.py    TF-IDF + Logistic Regression inference
        bot_detector.py       Isolation Forest, MinHash/LSH, bursts
        risk_engine.py        weighted score, bands, reasons
        train_review_model.py training and evaluation
        artifacts/            model files + metadata
    scripts/              prepare_sample_pool.py, rescore_all.py
    run_local.py          embedded PostgreSQL + uvicorn
  frontend/               React 19 + TypeScript + Vite
  sample_data/            sample CSV, images, generator
```

Restart notes: `run_local.py` stops the embedded server when it exits. To reset the demo,
stop the app and delete `backend/.pgdata` and `backend/storage` before the next start; the
sample dataset is seeded again.

---

## 7. Verification performed

- `npm run build` passes; the built app is served by FastAPI on port 8000.
- API checked with real requests: login, unauthenticated 401, invalid CSV returns 422 with
  row errors, valid CSV + images creates a dataset and completes analysis in about 4
  seconds, listing detail, status transitions (invalid 422, no-change 409, valid 200 with
  audit entry), PDF and CSV exports return correct content.
- UI checked in a browser at 1440x1000 on the login, overview, listings, listing detail,
  reviews, accounts, datasets, model lab, upload dialog, and the status action flow.
- The overview page also renders at 390x844 (mobile width) with no horizontal overflow.
  The browser console showed no errors.

Not verified: a cold start of `run_local.py` on a brand-new machine. The demo ran against
an already initialized `.pgdata`.

---

## 8. Known limitations

- The image model is an upstream model. Its accuracy figures are the authors' reported
  numbers. TrustLens did not re-measure them.
- The image model scores the whole image. It does not localise an edited region, and it
  reacts to compression, resizing, screenshots, and heavy retouching.
- The image model license is non-commercial (CC-BY-NC-4.0). This MVP is for evaluation.
- The review model is trained on Amazon English reviews. Other languages and marketplaces
  score differently. Recall 70% means about 30% of deceptive reviews are missed.
- The sample dataset is synthetic. Some genuine review texts come from a held-out corpus
  and mention products that do not match the listing. They are there to mix real language
  with generated text, not to be accurate product reviews.
- Behaviour detection needs enough reviews per account. Small datasets give weak signals.
- Scoring weights and bands are configurable defaults, not validated business policy.
- Auth is a single seeded admin with a long-lived JWT. There is no user management, rate
  limiting, or audit export beyond the per-listing trail.
