import React, { useEffect, useMemo, useState } from "react";
import {
  assignReviewer,
  bulkApprove,
  bulkAssign,
  bulkReject,
  bulkSubmit,
  finalSubmit,
  markDuplicate,
  rejectQuestion,
  resolveImageUrl,
  reviewQuestion,
  sendBackQuestion,
  startReview,
  submitForReview,
} from "../api/questionApi";
import ViewQuestionModal from "./ViewQuestionModal";

const statusClass = {
  Uploaded: "warning",
  Draft: "neutral",
  "Submitted for Review": "warning",
  "Assigned for Review": "info",
  "Under Review": "info",
  Approved: "success",
  Rejected: "danger",
  "Sent Back": "warning",
  Duplicate: "danger",
  Submitted: "success",
  Locked: "success",
};

function role(user) {
  return user?.role_name || "Viewer";
}

function isAdmin(user) {
  return role(user) === "Super Admin";
}

function isManager(user) {
  return role(user) === "Content Manager";
}

function isReviewer(user) {
  return role(user) === "Reviewer";
}

function isQa(user) {
  return role(user) === "QA Lead";
}

function isAuthor(user) {
  return role(user) === "Author";
}

function canAssign(user) {
  return isAdmin(user) || isManager(user);
}

function reviewerOptions(users) {
  return users.filter((user) => user.role_name === "Reviewer" && user.is_active);
}

export default function QuestionTable({
  title,
  status,
  questions,
  loading,
  onChanged,
  onEdit,
  currentUser,
  users = [],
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

  const selectedQuestions = useMemo(
    () => questions.filter((question) => selectedIds.includes(question.id)),
    [questions, selectedIds]
  );

  function toggleOne(id) {
    setSelectedIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id]
    );
  }

  function toggleAll() {
    setSelectedIds(allSelected ? [] : questions.map((question) => question.id));
  }

  function commentPrompt(label, required = false) {
    const comment = window.prompt(label, "");
    if (comment === null) return null;
    const cleaned = comment.trim();
    if (required && !cleaned) {
      setActionMessage("Comment is required.");
      return null;
    }
    return cleaned || null;
  }

  function reviewerPrompt(defaultValue = "") {
    const reviewers = reviewerOptions(users);
    const hint = reviewers.length
      ? reviewers.map((user) => user.email).join(", ")
      : "Enter reviewer email";
    const value = window.prompt(`Assign reviewer (${hint})`, defaultValue);
    if (value === null) return null;
    const cleaned = value.trim();
    if (!cleaned) {
      setActionMessage("Reviewer email is required.");
      return null;
    }
    return cleaned;
  }

  async function runAction(task, success) {
    setActionMessage("");
    try {
      await task();
      setActionMessage(success);
      onChanged?.();
    } catch (err) {
      setActionMessage(err?.response?.data?.detail || err.message);
    }
  }

  async function runSubmitForReview(question) {
    await runAction(
      () => submitForReview(question.id),
      `Question #${question.id} submitted for review.`
    );
  }

  async function runAssign(question) {
    const assignedTo = reviewerPrompt(question.assigned_to || "");
    if (!assignedTo) return;
    await runAction(
      () => assignReviewer(question.id, assignedTo, `Assigned to ${assignedTo}`),
      `Question #${question.id} assigned to ${assignedTo}.`
    );
  }

  async function runStartReview(question) {
    await runAction(
      () => startReview(question.id),
      `Question #${question.id} is under review.`
    );
  }

  async function runReview(question, action) {
    const needsComment = action === "Rejected" || action === "Sent Back";
    const comment = needsComment ? commentPrompt(`${action} comment`, true) : commentPrompt(`${action} comment`);
    if (needsComment && !comment) return;
    await runAction(
      () => reviewQuestion(question.id, action, comment),
      `Question #${question.id} marked ${action}.`
    );
  }

  async function runReject(question) {
    const comment = commentPrompt("Reject comment", true);
    if (!comment) return;
    await runAction(
      () => rejectQuestion(question.id, currentUser?.email, comment),
      `Question #${question.id} rejected.`
    );
  }

  async function runFinalSubmit(question) {
    await runAction(
      () => finalSubmit(question.id),
      `Question #${question.id} submitted and locked.`
    );
  }

  async function runQaSendBack(question) {
    const comment = commentPrompt("Send back comment", true);
    if (!comment) return;
    await runAction(
      () => sendBackQuestion(question.id, currentUser?.email, comment),
      `Question #${question.id} sent back.`
    );
  }

  async function runDuplicate(question) {
    const comment = commentPrompt("Duplicate comment");
    await runAction(
      () => markDuplicate(question.id, comment),
      `Question #${question.id} marked duplicate.`
    );
  }

  async function runBulkAssign() {
    if (!selectedIds.length) return setActionMessage("Select at least one question.");
    const assignedTo = reviewerPrompt("");
    if (!assignedTo) return;
    await runAction(async () => {
      const result = await bulkAssign(selectedIds, assignedTo, `Bulk assigned to ${assignedTo}`);
      const failed = result.failed_items?.length || 0;
      setActionMessage(`${result.updated_count} assigned. ${failed} failed.`);
    }, "Bulk assign complete.");
  }

  async function runBulkApprove() {
    if (!selectedIds.length) return setActionMessage("Select at least one question.");
    await runAction(async () => {
      const result = await bulkApprove(selectedIds, currentUser?.email);
      const failed = result.failed_items?.length || 0;
      setActionMessage(`${result.updated_count} approved. ${failed} failed.`);
    }, "Bulk approve complete.");
  }

  async function runBulkReject() {
    if (!selectedIds.length) return setActionMessage("Select at least one question.");
    const comment = commentPrompt("Bulk reject comment", true);
    if (!comment) return;
    await runAction(async () => {
      const result = await bulkReject(selectedIds, comment);
      const failed = result.failed_items?.length || 0;
      setActionMessage(`${result.updated_count} rejected. ${failed} failed.`);
    }, "Bulk reject complete.");
  }

  async function runBulkSubmit() {
    if (!selectedIds.length) return setActionMessage("Select at least one question.");
    await runAction(async () => {
      const result = await bulkSubmit(selectedIds, currentUser?.email);
      const failed = result.failed_items?.length || 0;
      setActionMessage(`${result.updated_count} submitted. ${failed} failed.`);
    }, "Bulk submit complete.");
  }

  function canEditQuestion(question) {
    if (question.is_locked || ["Submitted", "Locked"].includes(question.status)) return false;
    if (isAdmin(currentUser)) return true;
    return (
      isAuthor(currentUser) &&
      question.created_by === currentUser.email &&
      ["Draft", "Sent Back"].includes(question.status)
    );
  }

  function actionsFor(question) {
    if (question.is_locked || ["Submitted", "Locked"].includes(question.status)) return null;

    if (question.status === "Draft") {
      return (
        <>
          {isAuthor(currentUser) && question.created_by === currentUser.email && (
            <button className="qm-btn small success" type="button" onClick={() => runSubmitForReview(question)}>
              Submit for Review
            </button>
          )}
          {canAssign(currentUser) && (
            <button className="qm-btn small" type="button" onClick={() => runAssign(question)}>
              Assign
            </button>
          )}
        </>
      );
    }

    if (question.status === "Sent Back") {
      return (
        <>
          {isAuthor(currentUser) && question.created_by === currentUser.email && (
            <button className="qm-btn small success" type="button" onClick={() => runSubmitForReview(question)}>
              Submit for Review
            </button>
          )}
        </>
      );
    }

    if (question.status === "Submitted for Review" && canAssign(currentUser)) {
      return <button className="qm-btn small" type="button" onClick={() => runAssign(question)}>Assign Reviewer</button>;
    }

    if (question.status === "Assigned for Review") {
      const allowed = isAdmin(currentUser) || (isReviewer(currentUser) && question.assigned_to === currentUser.email);
      return allowed ? (
        <button className="qm-btn small primary" type="button" onClick={() => runStartReview(question)}>
          Start Review
        </button>
      ) : null;
    }

    if (question.status === "Under Review") {
      const allowed = isAdmin(currentUser) || (isReviewer(currentUser) && question.assigned_to === currentUser.email);
      return allowed ? (
        <>
          <button className="qm-btn small success" type="button" onClick={() => runReview(question, "Approved")}>Approve</button>
          <button className="qm-btn small danger" type="button" onClick={() => runReject(question)}>Reject</button>
          <button className="qm-btn small" type="button" onClick={() => runReview(question, "Sent Back")}>Send Back</button>
          <button className="qm-btn small ghost" type="button" onClick={() => runDuplicate(question)}>Duplicate</button>
        </>
      ) : null;
    }

    if (question.status === "Approved") {
      return isAdmin(currentUser) || isQa(currentUser) ? (
        <>
          <button className="qm-btn small success" type="button" onClick={() => runFinalSubmit(question)}>Final Submit</button>
          <button className="qm-btn small" type="button" onClick={() => runQaSendBack(question)}>Send Back</button>
        </>
      ) : null;
    }

    return null;
  }

  function bulkActionsFor() {
    if (!selectedIds.length) return null;
    const uniqueStatuses = new Set(selectedQuestions.map((question) => question.status));
    if (uniqueStatuses.size !== 1) return <span className="qm-muted">Select one status at a time</span>;
    const selectedStatus = selectedQuestions[0]?.status;

    if (["Draft", "Submitted for Review"].includes(selectedStatus) && canAssign(currentUser)) {
      return <button className="qm-btn primary" type="button" onClick={runBulkAssign}>Bulk Assign</button>;
    }
    if (selectedStatus === "Under Review" && (isAdmin(currentUser) || isReviewer(currentUser))) {
      return (
        <>
          <button className="qm-btn success" type="button" onClick={runBulkApprove}>Bulk Approve</button>
          <button className="qm-btn danger" type="button" onClick={runBulkReject}>Bulk Reject</button>
        </>
      );
    }
    if (selectedStatus === "Approved" && (isAdmin(currentUser) || isQa(currentUser))) {
      return <button className="qm-btn success" type="button" onClick={runBulkSubmit}>Bulk Submit</button>;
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
            {selectedIds.length > 0 ? ` - ${selectedIds.length} selected` : ""}
          </span>
        </div>
        <div className="qm-actions">{bulkActionsFor()}</div>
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
                <th className="qm-check-cell">
                  <input type="checkbox" checked={allSelected} onChange={toggleAll} />
                </th>
                <th>ID</th>
                <th>Image</th>
                <th>Type</th>
                <th>Question</th>
                <th>Answer</th>
                <th>Subject</th>
                <th>Difficulty</th>
                <th>Status</th>
                <th>Owner</th>
                <th>Reviewer</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {questions.map((question) => (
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
                  <td>
                    <div>{question.subject || "-"}</div>
                    <span className="qm-muted">{question.topic || ""}</span>
                  </td>
                  <td>{question.difficulty || "-"}</td>
                  <td><span className={`qm-pill ${statusClass[question.status] || "neutral"}`}>{question.status}</span></td>
                  <td>{question.created_by || "-"}</td>
                  <td>{question.assigned_to || question.reviewed_by || "-"}</td>
                  <td>
                    <div className="qm-actions">
                      <button className="qm-btn small" type="button" onClick={() => setViewing(question)}>View</button>
                      {canEditQuestion(question) && (
                        <button className="qm-btn small" type="button" onClick={() => onEdit?.(question)}>
                          Edit
                        </button>
                      )}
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
