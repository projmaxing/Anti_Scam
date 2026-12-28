import { AlertCircle, CheckCircle2, Download, FileSpreadsheet, Image as ImageIcon, Loader2, UploadCloud, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { api, ApiError } from "../api";
import { useWorkspace } from "../state";

const IMAGE_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"];
const IMAGE_ACCEPT = IMAGE_EXTENSIONS.join(",");

function isCsv(file: File): boolean {
  return file.name.toLowerCase().endsWith(".csv");
}

function isImage(file: File): boolean {
  const lower = file.name.toLowerCase();
  return IMAGE_EXTENSIONS.some((extension) => lower.endsWith(extension));
}

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function UploadModal() {
  const { uploadOpen, closeUpload, onUploaded, toast } = useWorkspace();
  const csvInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const [name, setName] = useState("");
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [imageFiles, setImageFiles] = useState<File[]>([]);
  const [csvDragging, setCsvDragging] = useState(false);
  const [imageDragging, setImageDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorList, setErrorList] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const reset = useCallback(() => {
    setName("");
    setCsvFile(null);
    setImageFiles([]);
    setError(null);
    setErrorList([]);
    setCsvDragging(false);
    setImageDragging(false);
    if (csvInputRef.current) csvInputRef.current.value = "";
    if (imageInputRef.current) imageInputRef.current.value = "";
  }, []);

  useEffect(() => {
    if (uploadOpen) {
      reset();
      setSubmitting(false);
    }
  }, [uploadOpen, reset]);

  useEffect(() => {
    if (!uploadOpen) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !submitting) closeUpload();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previous;
      window.removeEventListener("keydown", onKey);
    };
  }, [uploadOpen, submitting, closeUpload]);

  if (!uploadOpen) return null;

  const acceptCsv = (file: File | undefined | null) => {
    if (!file) return;
    if (!isCsv(file)) {
      setError("The marketplace dataset must be a .csv file.");
      setErrorList([]);
      return;
    }
    setError(null);
    setErrorList([]);
    setCsvFile(file);
    if (!name.trim()) setName(file.name.replace(/\.csv$/i, "").replace(/[_-]+/g, " "));
    if (file.size > 20 * 1024 * 1024) {
      setError("This CSV is larger than 20 MB. Split it into smaller uploads.");
    }
  };

  const acceptImages = (incoming: File[]) => {
    const valid = incoming.filter(isImage);
    if (valid.length === 0) {
      if (incoming.length > 0) setError("Choose image files (.jpg, .png, .webp, .bmp or .gif).");
      return;
    }
    setError(null);
    setErrorList([]);
    setImageFiles((current) => {
      const byName = new Map(current.map((file) => [file.name, file]));
      valid.forEach((file) => byName.set(file.name, file));
      return Array.from(byName.values());
    });
    if (imageInputRef.current) imageInputRef.current.value = "";
  };

  const onCsvDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setCsvDragging(false);
    acceptCsv(event.dataTransfer.files?.[0]);
  };

  const onImageDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setImageDragging(false);
    acceptImages(Array.from(event.dataTransfer.files ?? []));
  };

  const submit = async () => {
    if (!csvFile) {
      setError("Choose a CSV file before you start the analysis.");
      return;
    }
    if (csvFile.size > 20 * 1024 * 1024) {
      setError("This CSV is larger than 20 MB. Split it into smaller uploads.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setErrorList([]);
    const form = new FormData();
    if (name.trim()) form.append("name", name.trim());
    form.append("file", csvFile);
    imageFiles.forEach((file) => form.append("images", file));
    try {
      const dataset = await api.uploadDataset(form);
      reset();
      await onUploaded(dataset);
    } catch (err) {
      const apiError = err as ApiError;
      setError(apiError.message || "The dataset could not be analysed.");
      setErrorList(apiError.errors ?? []);
      setSubmitting(false);
    }
  };

  const downloadTemplate = async () => {
    try {
      await api.download("/api/datasets/template.csv", "trustlens_dataset_template.csv");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not download the template.", "error");
    }
  };

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && !submitting && closeUpload()}>
      <div className="modal upload-modal" role="dialog" aria-modal="true" aria-labelledby="upload-title">
        <header className="modal-head">
          <div>
            <div className="eyebrow">New analysis</div>
            <h2 id="upload-title">Upload a marketplace dataset</h2>
            <p>TrustLens validates the CSV, matches product images by filename and runs all four engines.</p>
          </div>
          <button type="button" className="icon-btn" onClick={closeUpload} disabled={submitting} aria-label="Close upload dialog">
            <X size={18} />
          </button>
        </header>

        <div className="modal-body">
          <div className="field">
            <label htmlFor="dataset-name">Dataset name <span className="optional">optional</span></label>
            <input
              id="dataset-name"
              className="input"
              type="text"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="e.g. Harbor Marketplace — December intake"
              maxLength={200}
              disabled={submitting}
            />
          </div>

          <div
            className={`dropzone ${csvDragging ? "dragging" : ""} ${csvFile ? "has-file" : ""}`}
            onDragOver={(event) => {
              event.preventDefault();
              setCsvDragging(true);
            }}
            onDragLeave={() => setCsvDragging(false)}
            onDrop={onCsvDrop}
            onClick={() => !submitting && csvInputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(event) => event.key === "Enter" && csvInputRef.current?.click()}
          >
            <input
              ref={csvInputRef}
              type="file"
              accept=".csv,text/csv"
              hidden
              onChange={(event) => acceptCsv(event.target.files?.[0])}
              disabled={submitting}
            />
            <span className={`dropzone-icon ${csvFile ? "done" : ""}`}>{csvFile ? <FileSpreadsheet size={22} /> : <UploadCloud size={22} />}</span>
            <div className="dropzone-text">
              <strong>{csvFile ? csvFile.name : "Drop the marketplace CSV here, or browse"}</strong>
              <span>
                {csvFile ? `${formatBytes(csvFile.size)} · ready to validate` : "One row per review. Listing-only rows are allowed for products with no reviews. Max 20 MB."}
              </span>
            </div>
            {csvFile && <CheckCircle2 size={19} className="dropzone-check" />}
          </div>

          <div
            className={`dropzone dropzone-images ${imageDragging ? "dragging" : ""} ${imageFiles.length > 0 ? "has-file" : ""}`}
            onDragOver={(event) => {
              event.preventDefault();
              setImageDragging(true);
            }}
            onDragLeave={() => setImageDragging(false)}
            onDrop={onImageDrop}
            onClick={() => !submitting && imageInputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(event) => event.key === "Enter" && imageInputRef.current?.click()}
          >
            <input
              ref={imageInputRef}
              type="file"
              accept={IMAGE_ACCEPT}
              multiple
              hidden
              onChange={(event) => acceptImages(Array.from(event.target.files ?? []))}
              disabled={submitting}
            />
            <span className={`dropzone-icon ${imageFiles.length > 0 ? "done" : ""}`}>
              {imageFiles.length > 0 ? <ImageIcon size={22} /> : <UploadCloud size={22} />}
            </span>
            <div className="dropzone-text">
              <strong>
                {imageFiles.length > 0
                  ? `${imageFiles.length} product image${imageFiles.length === 1 ? "" : "s"} selected`
                  : "Add product images, or browse"}
              </strong>
              <span>
                {imageFiles.length > 0
                  ? "Files are matched to image_file in the CSV. Click to add more."
                  : "Optional but recommended. Filenames must match image_file. Select multiple files."}
              </span>
            </div>
            {imageFiles.length > 0 && <CheckCircle2 size={19} className="dropzone-check" />}
          </div>

          {imageFiles.length > 0 && (
            <div className="file-chips">
              {imageFiles.slice(0, 5).map((file) => (
                <span className="file-chip" key={file.name}>
                  {file.name}
                  <button
                    type="button"
                    aria-label={`Remove ${file.name}`}
                    onClick={(event) => {
                      event.stopPropagation();
                      setImageFiles((current) => current.filter((item) => item.name !== file.name));
                    }}
                    disabled={submitting}
                  >
                    <X size={11} />
                  </button>
                </span>
              ))}
              {imageFiles.length > 5 && <span className="file-chip file-chip-more">+{imageFiles.length - 5} more</span>}
            </div>
          )}

          <div className="schema-note">
            <div className="schema-note-head">
              <strong>Expected columns</strong>
              <button type="button" className="link-btn" onClick={downloadTemplate} disabled={submitting}>
                <Download size={13} /> Download CSV template
              </button>
            </div>
            <div className="schema-tags">
              {["listing_id", "product_title", "image_file", "review_id", "reviewer_id", "rating", "review_text", "review_timestamp"].map((column) => (
                <code key={column}>{column}</code>
              ))}
            </div>
            <p>
              Optional: <code>category</code>, <code>price</code>, <code>seller_id</code>, <code>reviewer_name</code>, <code>verified_purchase</code>. Limit for this MVP: 2,000 listings and 5,000 reviews.
            </p>
          </div>

          {(error || errorList.length > 0) && (
            <div className="alert alert-error" role="alert">
              <AlertCircle size={18} />
              <div>
                <strong>{error ?? "The dataset has validation errors."}</strong>
                {errorList.length > 0 && (
                  <ul>
                    {errorList.slice(0, 6).map((item, index) => (
                      <li key={index}>{item}</li>
                    ))}
                    {errorList.length > 6 && <li>…and {errorList.length - 6} more. Fix the first errors and try again.</li>}
                  </ul>
                )}
              </div>
            </div>
          )}
        </div>

        <footer className="modal-foot">
          <span className="modal-foot-note">Analysis runs locally. A typical 50-listing dataset finishes in under a minute on CPU.</span>
          <div className="modal-actions">
            <button type="button" className="btn btn-secondary" onClick={closeUpload} disabled={submitting}>
              Cancel
            </button>
            <button type="button" className="btn btn-primary" onClick={submit} disabled={submitting || !csvFile}>
              {submitting ? (
                <>
                  <Loader2 size={15} className="spin" /> Validating &amp; scoring…
                </>
              ) : (
                <>
                  <UploadCloud size={15} /> Analyse dataset
                </>
              )}
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}
