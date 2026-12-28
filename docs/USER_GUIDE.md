# TrustLens — How to use it

This guide takes you from a stopped computer to a finished investigation.

---

## Step 0 — Start the app

Open a terminal in `TrustLens/backend`.

**First time only:**

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

**Every time:**

```bash
.venv/Scripts/python.exe run_local.py
```

Wait for these two lines:

```
PostgreSQL is ready on 127.0.0.1:<port>
TrustLens: http://127.0.0.1:8000
```

Open http://127.0.0.1:8000 in a browser.

> On macOS or Linux use `.venv/bin/python` instead of `.venv/Scripts/python.exe`.

---

## Step 1 — Log in

| Field | Value |
| --- | --- |
| Email | `admin@trustlens.local` |
| Password | `TrustLens#2026` |

The session lasts 12 hours. If the app says "Session expired", log in again.

---

## Step 2 — Read the Overview page

The demo dataset "Harbor Marketplace · November cohort" is already analysed. The page shows:

1. **KPI cards** — listings analysed, suspicious listings (High + Critical), suspicious reviews,
   coordinated accounts.
2. **Risk distribution** — the four risk bands and their share.
3. **Module contribution** — how much each module added to the risk score across the dataset.
4. **Top flagged listings** — click one to investigate.
5. **Dataset note** — warnings, for example an image that was not uploaded.

To move between pages, use the left sidebar: Overview, Investigations, Review signals,
Accounts & rings, Datasets, Model lab.

---

## Step 3 — Investigate a listing

1. Click **Investigations** in the sidebar, or a listing on the Overview page.
2. Pick a listing with a red **Critical** badge. The detail page opens.
3. Read from the top down:
   - **Risk score and band** — the combined score, priority, and evidence confidence.
   - **Product image** — the image, the AI-generation probability, and the forensic panel
     (compression, noise, EXIF, pixels). The forensic values are context, not proof.
   - **Module breakdown** — image, review, behaviour. Each shows its weight, its score and the
     points it added. A module without input shows "unavailable" and adds 0.
   - **Why this listing is flagged** — each reason with its module and points.
   - **Review evidence** — flagged reviews, suspicion score, highlighted tokens, duplicate
     group, rating, verified purchase.
   - **Reviewer behaviour** — behaviour scores and campaign membership.
4. Type a note in the investigation box.
5. Click **Mark reviewed**, **Clear listing**, or **Escalate**. The status changes and the audit
   trail records who did what and when.
6. Click **Reopen as open** if you need to undo the decision.

A listing moves through these statuses: `open` → `reviewed` → `cleared` or `escalated`.
Every change is saved in the audit trail.

---

## Step 4 — Upload your own dataset

1. Click **Datasets** in the sidebar.
2. Click **Upload dataset**.
3. Give the dataset a name (optional).
4. Choose a CSV file. The format must match the template. Click **Download template** on the
   page if you need an example.
5. Choose the product images. The file names must match the `image_file` column.
6. Click **Analyse dataset**.
7. Wait. The sample dataset (48 listings) takes about 30 seconds. A small file takes a few
   seconds. The engines run one time per listing.

After the run, the Datasets page shows counts and warnings. Open the dataset to see its
listings and exports.

### CSV rules

- One row per review. A listing with no review still needs one row.
- `listing_id` must be unique per listing and cannot be empty.
- `reviewer_id` is required when a row has a review.
- `review_timestamp` must be ISO 8601, for example `2026-11-04T14:30:00Z`.
- `price` must be a number of 0 or more.
- `verified_purchase` must be `yes` or `no`.
- If the file has errors, the app shows the row number and the column, and rejects the file.
  Nothing is saved.

### Upload limits

| Limit | Value |
| --- | --- |
| CSV size | 20 MB |
| Image size | 15 MB per file |
| Listings per dataset | 2,000 |
| Reviews per dataset | 5,000 |
| Images per upload | 2,000 |

---

## Step 5 — Use the other pages

- **Review signals** — all flagged reviews in the dataset. Filter by listing and read the
  signals for each review.
- **Accounts & rings** — reviewer behaviour scores, campaign labels, and the evidence for each
  ring.
- **Model lab** — model cards, metrics, thresholds and the scoring rules. Use this page in a
  demo or an interview to show that the numbers are real.

---

## Step 6 — Export results

On the Overview or Datasets page:

- **Export CSV** gives the listing table with scores, module scores, reasons and status.
- **Export PDF brief** gives a one-page summary: counts, risk distribution, top listings,
  recommendations.

The Datasets page also has a per-dataset review CSV.

---

## Step 7 — Stop and reset

- Stop: press `Ctrl+C` in the terminal. PostgreSQL stops too.
- Start again: run `run_local.py`. Your data is kept in `backend/.pgdata`. If an earlier run was
  force-killed, the script reuses the PostgreSQL server that is still running.
- Reset the demo: stop the app, delete `backend/.pgdata` and `backend/storage`, then start
  again. On the next start the sample dataset is seeded from `sample_data/`.

---

## Troubleshooting

| Problem | Cause and fix |
| --- | --- |
| `Port 8000 is already in use` | Another app uses the port. Stop it, or run `TRUSTLENS_PORT=8010 .venv/Scripts/python.exe run_local.py`. |
| `Image model not found` | `backend/app/ml/artifacts/image_model.onnx` is missing. Re-download the repository files. |
| Login fails | Check the email and password. The admin is created on first start with the values in `backend/.env`. |
| Upload says "validation errors" | Read the row number in the message. Fix the CSV and upload again. |
| Listing shows "No product image available" | The CSV name and the uploaded file name do not match, or the image was not uploaded. |
| The page is blank | Run `npm run build` in `frontend/`, then reload. |
| Analysis takes long | The image model runs on the CPU, about one second per image. |
| `PostgreSQL did not start` | A force-killed run left `postgres.exe` holding the data directory. End it in Task Manager, or delete `backend/.pgdata` to reset. |

---

## A 2-minute demo script

1. Log in. Say: "This is a trust and safety console for a marketplace."
2. On Overview, point to 17 suspicious listings out of 48. Say: "The scores come from three
   models, not from a spreadsheet."
3. Open the top Critical listing. Show the AI image probability, the review evidence and the
   ring membership. Say: "Every reason shows the points it added."
4. Mark it **Reviewed** with a note. Show the audit trail.
5. Open **Model lab**. Show the test metrics and the thresholds. Say: "The review classifier
   was trained here; the image model is a pre-trained Swin Transformer."
6. Open **Datasets** and start an upload. Say: "A real file goes through validation, then the
   same engines."
