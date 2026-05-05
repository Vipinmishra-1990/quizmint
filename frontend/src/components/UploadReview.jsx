import React, { useEffect, useMemo, useState } from "react";
import {
  bulkDeleteQuestions,
  keepUploaded,
  listQuestions,
  resolveImageUrl,
} from "../api/questionApi";
import ViewQuestionModal from "./ViewQuestionModal";

/**
 * Upload Review queue.
 *
 * Shows every row that the latest Excel upload(s) inserted with status="Uploaded".
 * Admin chooses Keep (-> Draft) or Delete (permanent remove) per row, or in bulk.
 * Once a row leaves the Uploaded status it disappears from this view.
 */
export default function UploadReview({ refreshKey, onChanged, currentUser }) {
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedIds, setSelectedIds] = useState([]);
  const [filterBatch, setFilterBatch] = useState("");
  const [actionMessage, setActionMessage] = useState("");
  const [viewing, setViewing] = useState(null);
  const [error, setError] = useState("");

  function load() {
    setLoading(true);
    setError("");
    listQuestions({ status: "Uploaded" })
      .then((data) => {
        setQuestions(data);
        setSelectedIds([]);
      })
      .catch((err) => setError(err?.response?.data?.detail || err.message))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    load();
  }, [refreshKey]);

  // Group rows by upload_batch_id for the optional batch filter pill list.
  const batches = useMemo(() => {
    const grouped = {};
    questions.forEach((row) => {
      const id = row.upload_batch_id || "manual";
      if (!grouped[id]) grouped[id] = { id, count: 0, sample: row };
      grouped[id].count += 1;
    });
    return Object.values(grouped).sort((a, b) => b.count - a.count);
  }, [questions]);

  const visible = useMemo(() => {
    if (!filterBatch) return questions;
    return questions.filter((row) => (row.upload_batch_id || "manual") === filterBatch);
  }, [questions, filterBatch]);

  const allVisibleSelected =
    visible.length > 0 && visible.every((row) => selectedIds.includes(row.id));

  function toggleOne(id) {
    setSelectedIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id]
    );
  }

  function toggleAll() {
    if (allVisibleSelected) {
      setSelectedIds((current) => current.filter((id) => !visible.some((row) => row.id === id)));
    } else {
      const visibleIds = visible.map((row) => row.id);
      setSelectedIds((current) => Array.from(new Set([...current, ...visibleIds])));
    }
  }

  async function runKeep() {
    if (!selectedIds.length) {
      setActionMessage("Select at least one question to keep.");
      return;
    }
    try {
      const result = await keepUploaded(selectedIds, currentUser?.email);
      const failed = result.failed_items?.length || 0;
      setActionMessage(`${result.updated_count} moved to Draft. ${failed} failed.`);
      load();
      onChanged?.();
    } catch (err) {
      setActionMessage(err?.response?.data?.detail || err.message);
    }
  }

  async function runDelete() {
    if (!selectedIds.length) {
      setActionMessage("Select at least one question to delete.");
      return;
    }
    if (!window.confirm(`Permanently delete ${selectedIds.length} uploaded question(s)?`)) return;
    try {
      const result = await bulkDeleteQuestions(selectedIds);
      const failed = result.failed_items?.length || 0;
      setActionMessage(`${result.deleted_count} deleted. ${failed} failed.`);
      load();
      onChanged?.();
    } catch (err) {
      setActionMessage(err?.response?.data?.detail || err.message);
    }
  }

  return (
    <section className="qm-panel">
      <div className="qm-table-header">
        <div className="qm-section-title">
          <h2>Upload Review</h2>
          <span>
            {loading
              ? "Loading uploaded rows..."
              : `${questions.length} pending review - ${selectedIds.length} selected`}
          </span>
        </div>
        <div className="qm-actions">
          <button className="qm-btn success" type="button" onClick={runKeep} disabled={!selectedIds.length}>
            Keep Selected (move to Draft)
          </button>
          <button className="qm-btn danger" type="button" onClick={runDelete} disabled={!selectedIds.length}>
            Delete Selected
          </button>
        </div>
      </div>

      {error && <div className="qm-alert error">{error}</div>}
      {actionMessage && <div className="qm-alert info">{actionMessage}</div>}

      {batches.length > 1 && (
        <div className="qm-batch-strip">
          <button
            type="button"
            className={`qm-batch-pill ${!filterBatch ? "active" : ""}`}
            onClick={() => setFilterBatch("")}
          >
            All batches ({questions.length})
          </button>
          {batches.map((batch) => (
            <button
              key={batch.id}
              type="button"
              className={`qm-batch-pill ${filterBatch === batch.id ? "active" : ""}`}
              onClick={() => setFilterBatch(batch.id)}
              title={`Batch ${batch.id}`}
            >
              {batch.id === "manual" ? "Manual" : `Batch ${batch.id.slice(0, 8)}`} ({batch.count})
            </button>
          ))}
        </div>
      )}

      {loading ? (
        <div className="qm-empty">Loading uploaded questions...</div>
      ) : !visible.length ? (
        <div className="qm-empty">
          No questions awaiting review. Upload an Excel file to populate this queue.
        </div>
      ) : (
        <div className="qm-table-wrap">
          <table className="qm-table">
            <thead>
              <tr>
                <th className="qm-check-cell">
                  <input type="checkbox" checked={allVisibleSelected} onChange={toggleAll} />
                </th>
                <th>ID</th>
                <th>Image</th>
                <th>Type</th>
                <th>Question</th>
                <th>Answer</th>
                <th>Subject</th>
                <th>Topic</th>
                <th>Difficulty</th>
                <th>Batch</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((question) => (
                <tr key={question.id}>
                  <td className="qm-check-cell">
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(question.id)}
                      onChange={() => toggleOne(question.id)}
                    />
                  </td>
                  <td>{question.id}</td>
                  <td>
                    {question.image_url ? (
                      <img className="qm-thumb" src={resolveImageUrl(question.image_url)} alt="" />
                    ) : (
                      <span className="qm-muted">None</span>
                    )}
                  </td>
                  <td><span className="qm-pill neutral">{question.question_type}</span></td>
                  <td className="qm-question-cell">
                    {question.case_text && <div className="qm-case-label">Case study</div>}
                    {question.question_text}
                  </td>
                  <td>{question.correct_answers || question.correct_answer || "-"}</td>
                  <td>{question.subject || "-"}</td>
                  <td>{question.topic || "-"}</td>
                  <td>{question.difficulty || "-"}</td>
                  <td className="qm-muted">
                    {question.upload_batch_id ? question.upload_batch_id.slice(0, 8) : "Manual"}
                  </td>
                  <td>
                    <div className="qm-actions">
                      <button className="qm-btn small" type="button" onClick={() => setViewing(question)}>
                        View
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {viewing && <ViewQuestionModal question={viewing} onClose={() => setViewing(null)} />}
    </section>
  );
}
