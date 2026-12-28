# TrustLens — Interview guide

This guide prepares you to explain TrustLens in an AI/ML or data engineering interview.
Every answer uses facts from this repository. Where a number comes from another source, the
answer says so.

---

## 1. The 30-second answer

> "TrustLens is a trust-and-safety console for a marketplace. An analyst uploads a product
> catalogue and product images. Three models score each listing: a Swin Transformer checks if
> the product image is AI-generated, a TF-IDF plus logistic regression classifier checks review
> text for deception, and an Isolation Forest with near-duplicate matching finds bot and
> coordinated accounts. A rule-based trust engine combines the three scores with fixed weights,
> 30/40/30, and gives a reason with points for every contribution. The analyst can then review,
> clear or escalate the listing, and export CSV or a PDF brief."

Then stop. Let the interviewer ask.

---

## 2. The 2-minute answer (architecture)

> "The backend is FastAPI with SQLAlchemy on PostgreSQL. The frontend is React and TypeScript.
> A dataset upload goes through four stages:
>
> 1. **Validation.** We parse the CSV, check required columns, types and duplicate keys, and
>    collect row-level errors. Nothing is written if the file is bad.
> 2. **Image module.** We match each listing to an uploaded image by file name, resize it to
>    224 by 224, and run a quantised Swin Transformer in ONNX Runtime. The output is a
>    probability that the image is artificial. Error Level Analysis, noise residuals, highlight
>    clipping and EXIF are shown as context only.
> 3. **Text and behaviour.** Every review goes to the review classifier. The same reviews go to
>    the behaviour module, which builds nine features per reviewer, runs an Isolation Forest,
>    finds near-duplicate text with MinHash and LSH, and looks for review bursts in a 30-minute
>    window.
> 4. **Trust engine.** It computes 0.30 × image + 0.40 × review + 0.30 × behaviour, assigns a
>    band and priority, builds the reason list, and stores the module breakdown as JSON.
>
> The results are saved in one transaction, with per-listing reasons, so the UI reads the
> stored evidence and never recomputes scores."

---

## 3. Questions about the problem

### Why is this problem hard?

Three reasons:

1. **No ground truth.** A marketplace does not know which listings are fake. We train the text
   model on a public labelled dataset, but the listing-level risk has no label.
2. **Adversaries adapt.** Sellers change text and images when they learn the detector.
3. **Evidence is weak alone.** One AI image is not proof of fraud, and one odd review is not
   proof of a bot. The product must combine signals and must show why.

### Who is the user, and what decision do they make?

A trust-and-safety analyst. The decision is: leave the listing, ask the seller for proof, hold
the reviews, or remove and escalate. The product is built around that decision: priority,
recommended action, evidence, and an audit trail.

### Why not just a classifier that outputs "fraud" or "not fraud"?

Because the labels do not exist and the cost of a wrong "fraud" label is high. The system gives
graded risk and keeps the evidence. A human makes the final call, and the audit trail records
it.

---

## 4. Questions about the image model

### What model, and why?

SMOGY AI-image detector: a Swin Transformer fine-tuned from `Organika/sdxl-detector`, exported
to int8 ONNX. I chose it because it is small enough for CPU inference, it is available as ONNX,
and Swin is strong on image texture and frequency cues. A CNN is cheaper but weaker on some
generators.

### What is the preprocessing?

EXIF orientation, RGB conversion, bicubic resize to 224 × 224, scale to 0-1, ImageNet mean and
standard deviation normalisation, then NCHW float32.

### What does the score mean?

The softmax probability of class 0, "artificial". 0.8 means the model thinks there is an 80%
chance the image is generated. It is not proof.

### Which metrics, and did you measure them?

The upstream authors report 98.2% in-domain accuracy, and out-of-domain accuracy of 90.8% on
DALL-E, 87.5% on Stable Diffusion, 83.3% on Flux and 75.6% on Imagen. I did not re-measure
these. The Model Lab page labels them as author-reported. This honesty matters in an interview.

### Why the auxiliary checks? Why not use them as a second classifier?

ELA, noise residual, clipping and EXIF have no reliable threshold. Studio lighting, JPEG export
and screenshots change them. They help an investigator read the image, so I show the values but
I do not mix them into the score. Mixing weak heuristics into a probability makes the output
harder to defend.

### Known failure cases

- Small local edits and inpainting are not localised.
- Images that were resized, screenshotted or heavily filtered move toward the decision boundary.
- Newer generators may be missed.
- The model licence is CC-BY-NC-4.0: non-commercial only.

---

## 5. Questions about the review model

### Why not BERT?

Three reasons:

1. **Latency and size.** The whole pipeline must run on a CPU laptop. A fine-tuned BERT is
   hundreds of MB and slower. The TF-IDF plus logistic regression model is 1.5 MB and scores a
   review in under a millisecond.
2. **Explainability.** Logistic regression gives exact token weights, so the UI can highlight
   the tokens that raised the score. BERT needs SHAP or attention work, and both are noisy.
3. **The baseline is honest.** F1 67.5% is not state of the art. It is a real, measured number
   for a cheap model. A BERT fine-tune is the next experiment, not a claim.

### What are the features?

Two TF-IDF blocks, both 45k features: word 1-2 grams with sublinear term frequency, and
character 3-5 grams inside word boundaries. Character n-grams catch obfuscation, misspellings
and repeated templates.

### How did you choose the threshold?

I swept 0.30 to 0.80 on the validation set. I took the F1-optimal threshold that keeps
precision at 0.65 or above, because a false fraud flag on a real review costs trust. The result
was 0.47. The rule is stored in the model metadata.

### What are the test metrics?

Accuracy 66.2%, precision 65.1%, recall 70.1%, F1 67.5%, ROC-AUC 0.728, PR-AUC 0.726,
calibration error 0.026, on 2,098 held-out reviews. Confusion matrix: 653 TN, 395 FP, 314 FN,
736 TP.

### Why is accuracy only 66%? Is that good?

Deception detection from text alone is a hard, noisy task. Published results on similar
datasets are often in the 60-75% range, and label noise is real. For this product the model is
one of three signals, not the decision. I report the number instead of hiding it.

### What is calibration error, and why do you report it?

Expected calibration error measures the gap between predicted probability and observed
frequency. 0.026 means that when the model says 60%, close to 60% of those reviews are
deceptive. Calibration matters because the listing score multiplies probabilities, so a badly
calibrated model would distort the combined score.

### Why `class_weight=balanced`?

The classes are close to even, but the cost of a missed deceptive review is higher. Balanced
weights improve recall. Precision fell slightly, which the threshold rule controls.

### What is the biggest weakness?

Domain shift. The model trained on Amazon English reviews. A different marketplace, language
or product category may score differently. The honest fix is to label a sample of the customer's
own data and re-tune or fine-tune.

### What about the label quality in DIFrauD?

Some labels were produced by relabelling an earlier public corpus. They can contain noise. That
caps the useful accuracy, and it is one reason the product combines signals.

---

## 6. Questions about bots and coordination

### Why an Isolation Forest?

Bot accounts are rare and diverse. There is no labelled "bot" set, so supervised learning is
not possible. Isolation Forest finds points that are easy to isolate in feature space, which
suits rare anomalies, and it needs no labels. It is fast and its output can be turned into an
interpretable score.

### What features?

Nine per reviewer: review count, reviews per day, rating variance, five-star share, average
text length, text length variance, verified purchase rate, listing spread, and burstiness (how
tightly the reviews cluster in time).

### Why not just use the anomaly score?

A single odd account is weak evidence. Coordination is stronger: several accounts, repeated
text and burst timing on more than one listing. I required all three before the app creates a
campaign: near-duplicate text, co-review within 30 minutes, and at least two listings, with at
least three accounts. That rule cut the false campaigns in the sample data.

### Why MinHash and LSH?

Comparing every review to every other review is quadratic. MinHash estimates Jaccard similarity
on shingles, and LSH buckets similar signatures, so the comparison is close to linear. The
sample dataset is small, but the design holds at scale.

### How do you explain a campaign to an analyst?

Each campaign stores the member accounts, the listings, the repeated text groups, the time
window, the number of accounts, and a confidence. The listing page shows the campaign label and
the strongest reviewer signal.

---

## 7. Questions about the trust engine

### Why weights 30/40/30?

Review text is the most direct evidence of deception, so it gets the largest weight. Image and
behaviour are corroborating signals. The weights are a documented default, not a validated
policy. They are configurable, and the Model Lab page shows them.

### Why not learn the weights?

There are no listing-level fraud labels, so a learned blend would be fitted to synthetic data
and would not generalise. Fixed, documented weights are more defensible for an MVP. With
analyst decisions stored in the audit trail, a future version could learn from reviewed cases.

### What happens when evidence is missing?

The module keeps its weight and adds 0 points. Weights are never redistributed. If a listing has
no image, it cannot reach Critical from review text alone. This is deliberate: missing evidence
must not amplify other signals. Evidence confidence falls too, because it is the weighted sum of
module confidences.

### How is the review module score aggregated?

0.70 × the highest review probability plus 0.30 × the mean of the top three probabilities. One
very suspicious review matters, but a cluster of suspicious reviews matters more.

### How is evidence confidence different from the model scores?

The model scores say "how risky". Evidence confidence says "how much did we see". A listing with
one review and no image can score high on text but still has low evidence confidence, which tells
the analyst to collect more data.

### Why four bands?

Analysts need a queue, not a number. Critical and High go to investigation, with P1/P2 priority.
Medium goes to the next moderation cycle. Low stays in monitoring. The floors are 75, 55, 30.

---

## 8. Questions about engineering

### Database schema

Six tables:

- `users` — analyst accounts, bcrypt password hashes.
- `datasets` — upload, status, warnings, counts, timestamps.
- `listings` — one row per listing, with risk score, band, priority, status, reasons, module
  scores, and image analysis as JSON.
- `reviews` — one row per review, with suspicion score, signals, top tokens, duplicate group.
- `reviewer_profiles` — behaviour features, bot score, campaign link.
- `campaigns` — ring label, members, listings, evidence.
- `action_logs` — append-only audit trail with user, action, note, time.

Foreign keys cascade from the dataset, so deleting a dataset removes its rows.

### Why JSON columns for reasons and signals?

The reason list has a variable shape and is read as a whole. Normalising it into rows adds joins
without a query need. The trade-off is weaker database-level validation. At larger scale I would
move reasons into a table or a document store.

### How is a status change made safe?

`PATCH /api/listings/{id}/status` checks that the target status is valid, rejects a no-op change
with 409, updates the listing, appends an action log in the same transaction, and commits. The
response reloads the listing with `populate_existing` so the new audit row appears immediately.
I found a real bug here: the stale relationship returned an empty action list, and I fixed it.

### Authentication and security

Email and password login, bcrypt hashes, JWT bearer token with a 12-hour expiry. Every dataset
and listing route requires a valid token. Files are stored outside the app directory and served
through a mounted path. Upload limits are enforced by size, extension and count. Known gaps:
one seeded admin, no rate limiting, default secret in development, no per-user data scoping.

### Handling a bad upload

Validation runs before anything is saved. Errors are collected per row and per column and
returned as 422 with a list. If analysis fails after the dataset row is created, the dataset is
marked `failed` with the error message, and the transaction is rolled back.

### Performance

The CSV parse and the text model are fast. The image model dominates: about one second per
image on CPU, two threads. The sample dataset (47 images, 236 reviews) finishes in about 30
seconds. Results are cached by file hash inside one process. For scale, the next steps are a
task queue, batched ONNX inference, and a GPU worker.

### Why embedded PostgreSQL?

For a zero-setup demo: `run_local.py` starts PostgreSQL from a Python wheel and points the app
at it. Production uses `DATABASE_URL` with a normal server. The same code path runs in both.

### Frontend choices

React 19 and TypeScript with Vite. The dashboard uses Recharts. The API client keeps the token
and handles 401. The built assets are served by FastAPI, so one process serves the whole app.
The UI has a design system with tokens, and it is responsive down to 390 px.

### Testing and verification

I tested the API with real requests: 401 without a token, 422 for invalid CSV and invalid
status, 201 for a valid upload, 409 for a no-op status change, 200 for exports with the right
content. I verified the UI in a browser at 1440 px and 390 px, and checked the console for
errors. The frontend build passes. I did not run a cold start on a fresh machine. There is no
automated test suite yet; that is a known gap.

---

## 9. Questions about results and impact

### What results does the demo show?

48 listings: 5 Critical, 12 High, 6 Medium, 25 Low. 17 suspicious listings. 75 of 236 reviews
flagged. 12 coordinated accounts in 2 campaigns. Mean risk 43.6.

### How would you measure success in production?

Four measures:

1. Precision of escalated cases: how many escalations led to a confirmed action.
2. Analyst time per case.
3. Coverage: share of fraud found before customer reports.
4. False-flag rate on good sellers.

The audit trail already collects the labels needed for the first one.

### What would you do with more time?

See `docs/IMPROVEMENTS.md`. In short: BERT or a small language model for reviews with a
distillation step, a labelled pilot set from the customer, async processing with a queue,
per-account scoping, a test suite, and evaluation on real seller data.

---

## 10. Honest limitation answers

Use these when the interviewer pushes.

- "The image metrics are the authors' numbers and I did not re-measure them."
- "The text model is a baseline, not state of the art. Recall is 70%, so it misses about 30% of
  deceptive reviews."
- "The listing-level fraud label does not exist, so the combined score is not measured against
  ground truth. It is a ranking tool with evidence."
- "The demo data is synthetic; I built it to exercise the pipeline, not to prove accuracy."
- "The image model is non-commercial licensed, so this is an evaluation build."
- "There is no automated test suite; API behaviour was verified by hand."

Interviewers respect these sentences more than inflated claims.

---

## 11. Questions you can ask them

1. How do you get ground-truth labels for trust and safety work today?
2. What is the cost of a false fraud flag for your sellers?
3. Who reviews the evidence, and what is their queue size per day?
4. Which signals do you already have (purchase records, device data, account age)?
5. What is the latency budget for a catalogue scan?
6. How do you handle model drift when sellers adapt?

---

## 12. Quick fact sheet

| Item | Value |
| --- | --- |
| Backend | FastAPI, SQLAlchemy 2, PostgreSQL |
| Frontend | React 19, TypeScript, Vite, Recharts |
| Image model | SMOGY Swin Transformer, int8 ONNX, 224×224 |
| Review model | TF-IDF word + char, Logistic Regression, C=0.5 |
| Review training data | DIFrauD product_reviews, 16,776 / 2,097 / 2,098 |
| Review threshold | 0.47 |
| Review test F1 | 67.5% |
| Review test ROC-AUC | 0.728 |
| Behaviour | Isolation Forest (300 trees), 9 features, MinHash/LSH, 30-minute bursts |
| Weights | image 30%, review 40%, behaviour 30% |
| Bands | Critical ≥ 75, High 55, Medium 30, Low < 30 |
| Demo counts | 48 listings, 236 reviews, 49 accounts, 2 campaigns |
| Demo risk mix | 5 / 12 / 6 / 25 |
