import React, { useEffect, useMemo, useState } from "react";
import {
  bulkDeleteQuestions,
  bulkStatus,
  changeStatus,
  deleteQuestion,
  resolveImageUrl,
} from "../api/questionApi";
import ViewQuestionModal from "./ViewQuestionModal";

const statusClass = {
  Uploaded: "warning",
  Draft: "neutral",
  Submitted: "success",
  Approved: "info",
  Rejected: "danger",
};

// Per-status workflow:
//   Uploaded  -> Keep (Draft) | Delete (handled by UploadReview, not here)
//   Draft     -> Approve | Reject | Edit | Delete
//   Approved  -> Submit (final). No delete.
//   Submitted -> View only. Final.
//   Rejected  -> View | Edit | Delete
const SHOW_SELECTION = new Set(["Draft", "Approved", "Rejected"]);
const DELETABLE = new Set(["Uploaded", "Draft", "Rejected"]);

export default function QuestionTable({
  title,
  status,
  questions,
  loading,
  onChanged,
  onEdit,
}) {
  const [selectedIds, setSelectedIds] = useState([]);
  const [viewing, setViewing] = useState(null);
  const [actionMessage, setActionMessage] = useState("");

  useEffect(() => {
    setSelectedIds([]);
  }, [questions]);

  const allSelected = useMemo(
    () => questions.length > 0 && selectedIds.length === questions.length,
    [questions, selectedIds]
  );

  const showSelection = SHOW_SELECTION.has(status);

  function toggleOne(id) {
    setSelectedIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id]
    );
  }

  function toggleAll() {
    setSelectedIds(allSelected ? [] : questions.map((question) => question.id));
  }

  async function runSingleStatus(question, newStatus) {
    try {
      await changeStatus(question.id, newStatus, "Vipin");
      onChanged?.();
    } catch (err) {
      alert(err?.response?.data?.detail || err.message);
    }
  }

  async function runBulk(newStatus) {
    if (!selectedIds.length) {
      setActionMessage("Select at least one question.");
      return;
    }

    try {
      const result = await bulkStatus(selectedIds, newStatus, "Vipin");
      const failed = result.failed_items?.length || 0;
      setActionMessage(`${result.updated_count} updated. ${failed} failed.`);
      onChanged?.();
    } catch (err) {
      setActionMessage(err?.response?.data?.detail || err.message);
    }
  }

  async function runBulkDelete() {
    if (!selectedIds.length) {
      setActionMessage("Select at least one question.");
      return;
    }
    if (!window.confirm(`Permanently delete ${selectedIds.length} selected question(s)?`)) return;

    try {
      const result = await bulkDeleteQuestions(selectedIds);
      const failed = result.failed_items?.length || 0;
      setActionMessage(`${result.deleted_count} deleted. ${failed} blocked (Approved/Submitted are protected).`);
      onChanged?.();
    } catch (err) {
      setActionMessage(err?.response?.data?.detail || err.message);
    }
  }

  async function remove(question) {
    if (!DELETABLE.has(question.status)) {
      alert(
        `Status '${question.status}' is locked. Only Uploaded, Draft, and Rejected questions can be deleted.`
      );
      return;
    }
    if (!window.confirm(`Permanently delete question #${question.id}?`)) return;
    try {
      await deleteQuestion(question.id);
      onChanged?.();
    } catch (err) {
      alert(err?.response?.data?.detail || err.message);
    }
  }

  function actionsFor(question) {
    if (status === "Draft") {
      return (
        <>
          <button className="qm-btn small" type="button" onClick={() => onEdit?.(question)}>Edit</button>
          <button className="qm-btn small success" type="button" onClick={() => runSingleStatus(question, "Approved")}>Approve</button>
          <button className="qm-btn small danger" type="button" onClick={() => runSingleStatus(question, "Rejected")}>Reject</button>
          <button className="qm-btn small" type="button" onClick={() => remove(question)}>Delete</button>
        </>
      );
    }

    if (status === "Approved") {
      return (
        <button
          className="qm-btn small success"
          type="button"
          onClick={() => runSingleStatus(question, "Submitted")}
        >
          Submit (Final)
        </button>
      );
    }

    if (status === "Rejected") {
      return (
        <>
          <button className="qm-btn small" type="button" onClick={() => onEdit?.(question)}>Edit</button>
          <button className="qm-btn small danger" type="button" onClick={() => remove(question)}>Delete</button>
        </>
      );
    }

    // Submitted: view-only
    return null;
  }

  function bulkActionsFor(currentStatus) {
    if (currentStatus === "Draft") {
      return (
        <>
          <button className="qm-btn success" type="button" onClick={() => runBulk("Approved")}>
            Approve Selected
          </button>
          <button className="qm-btn danger" type="button" onClick={() => runBulk("Rejected")}>
            Reject Selected
          </button>
          <button className="qm-btn ghost" type="button" onClick={runBulkDelete}>
            Delete Selected
          </button>
        </>
      );
    }
    if (currentStatus === "Approved") {
      return (
        <button className="qm-btn success" type="button" onClick={() => runBulk("Submitted")}>
          Submit Selected (Final)
        </button>
      );
    }
    if (currentStatus === "Rejected") {
      return (
        <button className="qm-btn danger" type="button" onClick={runBulkDelete}>
          Delete Selected
        </button>
      );
    }
    return null;
  }

  return (
    <section className="qm-panel">
      <div className="qm-table-header">
        <div className="qm-section-title">
          <h2>{title}</h2>
          <span>
            {questions.length} question{questions.length === 1 ? "" : "s"}
            {showSelection && selectedIds.length > 0 ? ` · ${selectedIds.length} selected` : ""}
          </span>
        </div>
        {showSelection && (
          <div className="qm-actions">{bulkActionsFor(status)}</div>
        )}
      </div>

      {actionMessage && <div className="qm-alert info">{actionMessage}</div>}

      {loading ? (
        <div className="qm-empty">Loading questions...</div>
      ) : !questions.length ? (
        <div className="qm-empty">No {status.toLowerCase()} questions found.</div>
      ) : (
        <div className="qm-table-wrap">
          <table className="qm-table">
            <thead>
              <tr>
                {showSelection && (
                  <th className="qm-check-cell">
                    <input type="checkbox" checked={allSelected} onChange={toggleAll} />
                  </th>
                )}
                <th>ID</th>
                <th>Image</th>
                <th>Type</th>
                <th>Question</th>
                <th>Answer</th>
                <th>Subject</th>
                <th>Difficulty</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {questions.map((question) => (
                <tr key={question.id}>
                  {showSelection && (
                    <td className="qm-check-cell">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(question.id)}
                        onChange={() => toggleOne(question.id)}
                      />
                    </td>
                  )}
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
                  <td>
                    <div>{question.subject || "-"}</div>
                    <span className="qm-muted">{question.topic || ""}</span>
                  </td>
                  <td>{question.difficulty || "-"}</td>
                  <td><span className={`qm-pill ${statusClass[question.status] || "neutral"}`}>{question.status}</span></td>
                  <td>
                    <div className="qm-actions">
                      <button className="qm-btn small" type="button" onClick={() => setViewing(question)}>View</button>
                      {actionsFor(question)}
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
