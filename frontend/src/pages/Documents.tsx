import { type ChangeEvent, useCallback, useEffect, useState } from "react";
import { api, messageOf, type StudyDocument } from "../api";

// The server checks this too. But a proxy cuts off a far bigger upload midway, which the browser
// can only report as a lost connection, so we say it clearly first.
const MAX_BYTES = 20 * 1024 * 1024;

const STATUS_TEXT = {
  pending: "Waiting",
  processing: "Reading",
  ready: "Ready",
  failed: "Failed",
};

export function Documents() {
  const [documents, setDocuments] = useState<StudyDocument[] | null>(null);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);

  const load = useCallback(
    () => api.documents().then(setDocuments, (problem) => setError(messageOf(problem))),
    [],
  );
  useEffect(() => void load(), [load]);

  // Uploads are read in the background, so look again every 2 seconds until all are done.
  const waiting = documents?.some((d) => d.status === "pending" || d.status === "processing");
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(load, 2000);
    return () => clearInterval(timer);
  }, [waiting, load]);

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const input = event.target;
    const file = input.files?.[0];
    if (!file) return;
    if (file.size > MAX_BYTES) {
      setError("The file is larger than 20 MB.");
      input.value = "";
      return;
    }
    setUploading(true);
    setError("");
    try {
      await api.upload(file);
      await load();
    } catch (problem) {
      setError(messageOf(problem));
    }
    setUploading(false);
    input.value = ""; // so the same file can be picked again
  }

  async function remove(document: StudyDocument) {
    if (!confirm(`Delete "${document.title}" and its quiz questions?`)) return;
    try {
      await api.deleteDocument(document.id);
      await load();
    } catch (problem) {
      setError(messageOf(problem));
    }
  }

  return (
    <>
      <h1>Documents</h1>
      <label className="upload">
        {uploading ? "Uploading..." : "Add a PDF (up to 20 MB)"}
        <input type="file" accept="application/pdf" disabled={uploading} onChange={upload} />
      </label>
      {error && <p role="alert">{error}</p>}
      {documents?.length === 0 && <p>No documents yet. Add your first PDF to start.</p>}
      <ul className="list">
        {documents?.map((document) => (
          <li key={document.id}>
            <div>
              <strong>{document.title}</strong>
              <small>
                <span className={`status ${document.status}`}>{STATUS_TEXT[document.status]}</span>
                {document.page_count !== null && ` · ${document.page_count} pages`}
                {document.error && ` · ${document.error}`}
              </small>
            </div>
            <button onClick={() => remove(document)}>Delete</button>
          </li>
        ))}
      </ul>
    </>
  );
}
