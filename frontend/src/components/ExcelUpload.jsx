import React, { useMemo, useState } from "react";
import { excelTemplateUrl, exportExcelUrl, uploadExcel } from "../api/questionApi";

const TEMPLATE_TYPES = [
  { value: "MCQ-4", label: "MCQ with 4 options" },
  { value: "MCQ-5", label: "MCQ with 5 options" },
  { value: "MULTI_SELECT", label: "Multiple answers correct" },
  { value: "FILL_BLANK", label: "Fill in the blanks" },
  { value: "TRUE_FALSE", label: "True / False" },
  { value: "MATCHING", label: "Matching" },
  { value: "CASE_STUDY", label: "Case study" },
];

export default function ExcelUpload({ onUploaded, onSwitchTab, currentUser }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [selectedTypes, setSelectedTypes] = useState(TEMPLATE_TYPES.map((type) => type.value));
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  const templateHref = useMemo(() => excelTemplateUrl(selectedTypes), [selectedTypes]);

  function chooseFile(event) {
    const file = event.target.files?.[0];
    setResult(null);
    setError("");
    if (!file) {
      setSelectedFile(null);
      return;
    }

    const lowerName = file.name.toLowerCase();
    if (!lowerName.endsWith(".xlsx") && !lowerName.endsWith(".xls")) {
      setSelectedFile(null);
      setError("Only .xlsx and .xls files are accepted.");
      event.target.value = "";
      return;
    }

    setSelectedFile(file);
  }

  function toggleType(questionType) {
    setSelectedTypes((current) => (
      current.includes(questionType)
        ? current.filter((item) => item !== questionType)
        : [...current, questionType]
    ));
  }

  function selectAllTemplateTypes() {
    setSelectedTypes(TEMPLATE_TYPES.map((type) => type.value));
  }

  function clearTemplateTypes() {
    setSelectedTypes([]);
  }

  async function startUpload() {
    if (!selectedFile) {
      setError("Select an Excel file first.");
      return;
    }

    setBusy(true);
    setError("");
    setResult(null);
    try {
      const data = await uploadExcel(selectedFile);
      setResult(data);
      setSelectedFile(null);
      onUploaded?.();
    } catch (err) {
      const message = err?.response?.data?.detail || err.message || "Upload failed";
      setError(typeof message === "string" ? message : JSON.stringify(message));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="qm-stack">
      <section className="qm-panel qm-template-panel">
        <div className="qm-section-title">
          <h2>Excel Template Builder</h2>
          <span>Select the question formats you want in the upload template.</span>
        </div>

        <div className="qm-template-grid">
          {TEMPLATE_TYPES.map((type) => (
            <label className="qm-check-card" key={type.value}>
              <input
                type="checkbox"
                checked={selectedTypes.includes(type.value)}
                onChange={() => toggleType(type.value)}
              />
              <span>{type.label}</span>
              <small>{type.value}</small>
            </label>
          ))}
        </div>

        <div className="qm-template-actions">
          <button className="qm-btn ghost" type="button" onClick={selectAllTemplateTypes}>
            Select All
          </button>
          <button className="qm-btn ghost" type="button" onClick={clearTemplateTypes}>
            Clear
          </button>
          <a
            className={`qm-btn primary ${selectedTypes.length ? "" : "disabled"}`}
            href={selectedTypes.length ? templateHref : undefined}
            aria-disabled={!selectedTypes.length}
          >
            Download Selected Template
          </a>
        </div>

        <div className="qm-help">
          The downloaded file includes an Upload_Template sheet and an Instructions sheet.
          Keep the column names unchanged before uploading.
        </div>
      </section>

      <section className="qm-panel">
        <div className="qm-section-title">
          <h2>Excel Upload</h2>
          <span>Select a completed Excel file first, then upload after reviewing the filename.</span>
        </div>

        {error && <div className="qm-alert error">{error}</div>}
        {busy && <div className="qm-alert info">Uploading and validating rows...</div>}

        <div className="qm-upload-row">
          <label className="qm-file-picker">
            <input type="file" accept=".xlsx,.xls" onChange={chooseFile} disabled={busy} />
            Choose Excel File
          </label>
          <div className="qm-selected-file">
            {selectedFile ? selectedFile.name : "No file selected"}
          </div>
          <button className="qm-btn primary" type="button" onClick={startUpload} disabled={!selectedFile || busy}>
            Upload
          </button>
          <a className="qm-btn success" href={exportExcelUrl()}>
            Export to Excel
          </a>
        </div>

        <div className="qm-help">
          Required columns: question_text, question_type, correct_answers, subject, difficulty, created_by.
          Optional image column: image_url.
        </div>

        {result && (
          <>
          {result.validation_failed && (
            <div className="qm-alert error">
              {result.message || "No rows were inserted because validation failed."}
            </div>
          )}
          {!result.validation_failed && result.message && (
            <div className="qm-alert success">
              {result.message}
              {result.upload_batch_id && (
                <span className="qm-muted"> (batch {String(result.upload_batch_id).slice(0, 8)})</span>
              )}
            </div>
          )}
          <div className="qm-result-grid">
            <div><strong>{result.total_rows}</strong><span>Total rows</span></div>
            <div>
              <strong>{result.successfully_inserted_rows}</strong>
              <span>{currentUser?.role_name === "Author" ? "Saved as Draft" : "Sent to Upload Review"}</span>
            </div>
            <div><strong>{result.failed_rows}</strong><span>Failed</span></div>
          </div>
          {!result.validation_failed && result.successfully_inserted_rows > 0 && onSwitchTab && (
            <div className="qm-template-actions">
              <button
                type="button"
                className="qm-btn primary"
                onClick={() => onSwitchTab(currentUser?.role_name === "Author" ? "My Drafts" : "Upload Review")}
              >
                {currentUser?.role_name === "Author" ? "Go to My Drafts" : "Go to Upload Review"}
              </button>
            </div>
          )}
          </>
        )}

        {result?.errors?.length > 0 && (
          <div className="qm-error-table">
            <h3>Row-wise Errors</h3>
            <table className="qm-table">
              <thead>
                <tr>
                  <th>Row</th>
                  <th>Error</th>
                </tr>
              </thead>
              <tbody>
                {result.errors.map((item, index) => (
                  <tr key={`${item.row}-${index}`}>
                    <td>{item.row}</td>
                    <td>{item.error}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
