import React, { useEffect, useMemo, useState } from "react";
import {
  exportQuestionsExcel,
  exportQuestionsPDF,
  getQuestions,
  resolveImageUrl,
} from "../api/questionApi";
import ViewQuestionModal from "./ViewQuestionModal";

const EMPTY_FILTERS = {
  keyword: "",
  domain: "",
  subject: "",
  topic: "",
  subtopic: "",
  difficulty: "",
  question_type: "",
  class_level: "",
  skill: "",
  tags: "",
  status: "",
  created_by: "",
  reviewed_by: "",
  assigned_to: "",
};

const STATUS_PILL = {
  Uploaded: "warning",
  Draft: "neutral",
  "Submitted for Review": "warning",
  "Assigned for Review": "info",
  "Under Review": "info",
  Submitted: "success",
  Approved: "success",
  Rejected: "danger",
  "Sent Back": "warning",
  Duplicate: "danger",
  Locked: "success",
};

function canEditQuestion(question, currentUser) {
  if (question.is_locked || ["Submitted", "Locked"].includes(question.status)) return false;
  if (currentUser?.role_name === "Super Admin") return true;
  return (
    currentUser?.role_name === "Author" &&
    question.created_by === currentUser.email &&
    ["Draft", "Sent Back"].includes(question.status)
  );
}

export default function QuestionBank({ refreshKey, onEdit, initialFilters = {}, currentUser }) {
  const [draftFilters, setDraftFilters] = useState(EMPTY_FILTERS);
  const [appliedFilters, setAppliedFilters] = useState(EMPTY_FILTERS);
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [viewing, setViewing] = useState(null);
  const [selectedIds, setSelectedIds] = useState([]);

  useEffect(() => {
    const nextFilters = { ...EMPTY_FILTERS, ...initialFilters };
    setDraftFilters(nextFilters);
    setAppliedFilters(nextFilters);
  }, [initialFilters]);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError("");

    getQuestions(appliedFilters)
      .then((data) => {
        if (alive) {
          setQuestions(data);
          setSelectedIds([]);
        }
      })
      .catch((err) => {
        if (alive) setError(err?.response?.data?.detail || err.message);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });

    return () => {
      alive = false;
    };
  }, [appliedFilters, refreshKey]);

  const allSelected = useMemo(
    () => questions.length > 0 && selectedIds.length === questions.length,
    [questions, selectedIds]
  );

  function change(event) {
    setDraftFilters({ ...draftFilters, [event.target.name]: event.target.value });
  }

  function search() {
    setAppliedFilters({ ...draftFilters });
  }

  function reset() {
    setDraftFilters(EMPTY_FILTERS);
    setAppliedFilters(EMPTY_FILTERS);
    setSelectedIds([]);
  }

  function toggleOne(id) {
    setSelectedIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id]
    );
  }

  function toggleAll() {
    setSelectedIds(allSelected ? [] : questions.map((question) => question.id));
  }

  // Export builds a URL that includes the current filters PLUS, if any rows are
  // ticked, a question_ids filter so the backend exports just the selection.
  const exportFilters = useMemo(() => {
    if (selectedIds.length) {
      return { ...appliedFilters, question_ids: selectedIds };
    }
    return appliedFilters;
  }, [appliedFilters, selectedIds]);

  const exportLabelSuffix = selectedIds.length
    ? `Selected (${selectedIds.length})`
    : "Filtered";

  return (
    <div className="qm-stack">
      <section className="qm-panel qm-filter-panel">
        <div className="qm-section-title">
          <h2>Question Bank Filters</h2>
          <span>Search first, then export the same filtered (or selected) result.</span>
        </div>

        <div className="qm-filter-grid">
          <label>
            Keyword
            <input
              name="keyword"
              value={draftFilters.keyword}
              onChange={change}
              placeholder="MS Office, Excel, formula..."
            />
          </label>
          <label>
            Domain
            <input name="domain" value={draftFilters.domain} onChange={change} placeholder="Computer Skills" />
          </label>
          <label>
            Subject
            <input name="subject" value={draftFilters.subject} onChange={change} placeholder="Computer Fundamentals" />
          </label>
          <label>
            Topic
            <input name="topic" value={draftFilters.topic} onChange={change} placeholder="MS Office" />
          </label>
          <label>
            Subtopic
            <input name="subtopic" value={draftFilters.subtopic} onChange={change} placeholder="MS Excel" />
          </label>
          <label>
            Difficulty
            <select name="difficulty" value={draftFilters.difficulty} onChange={change}>
              <option value="">Any</option>
              <option>Easy</option>
              <option>Medium</option>
              <option>Difficult</option>
              <option>Hard</option>
            </select>
          </label>
          <label>
            Question Type
            <select name="question_type" value={draftFilters.question_type} onChange={change}>
              <option value="">Any</option>
              <option>MCQ-4</option>
              <option>MCQ-5</option>
              <option>MULTI_SELECT</option>
              <option>FILL_BLANK</option>
              <option>TRUE_FALSE</option>
              <option>MATCHING</option>
              <option>CASE_STUDY</option>
            </select>
          </label>
          <label>
            Class Level
            <input name="class_level" value={draftFilters.class_level} onChange={change} placeholder="Class 8, SSC, Banking..." />
          </label>
          <label>
            Skill
            <input name="skill" value={draftFilters.skill} onChange={change} placeholder="Productivity" />
          </label>
          <label>
            Tags
            <input name="tags" value={draftFilters.tags} onChange={change} placeholder="word, excel, powerpoint" />
          </label>
          <label>
            Status
            <select name="status" value={draftFilters.status} onChange={change}>
              <option value="">Any</option>
              <option>Uploaded</option>
              <option>Draft</option>
              <option>Submitted for Review</option>
              <option>Assigned for Review</option>
              <option>Under Review</option>
              <option>Approved</option>
              <option>Submitted</option>
              <option>Rejected</option>
              <option>Sent Back</option>
              <option>Duplicate</option>
              <option>Locked</option>
            </select>
          </label>
          <label>
            Created By
            <input name="created_by" value={draftFilters.created_by} onChange={change} placeholder="Vipin" />
          </label>
          <label>
            Reviewed By
            <input name="reviewed_by" value={draftFilters.reviewed_by} onChange={change} placeholder="Reviewer name" />
          </label>
          <label>
            Assigned To
            <input name="assigned_to" value={draftFilters.assigned_to} onChange={change} placeholder="reviewer@quizmint.local" />
          </label>
        </div>

        <div className="qm-filter-actions">
          <button className="qm-btn primary" type="button" onClick={search}>
            Search
          </button>
          <button className="qm-btn ghost" type="button" onClick={reset}>
            Reset Filters
          </button>
        </div>
      </section>

      <section className="qm-panel">
        <div className="qm-table-header">
          <div className="qm-section-title">
            <h2>Question Bank</h2>
            <span>
              {loading
                ? "Fetching questions..."
                : `${questions.length} matching question${questions.length === 1 ? "" : "s"} - ${selectedIds.length} selected`}
            </span>
          </div>
          <div className="qm-actions">
            <a className="qm-btn success" href={exportQuestionsExcel(exportFilters)}>
              Export {exportLabelSuffix} Excel
            </a>
            <a className="qm-btn primary" href={exportQuestionsPDF(exportFilters)}>
              Export {exportLabelSuffix} PDF
            </a>
          </div>
        </div>

        {error && <div className="qm-alert error">{error}</div>}

        {loading ? (
          <div className="qm-empty">Loading question bank...</div>
        ) : !questions.length ? (
          <div className="qm-empty">No questions match the current filters.</div>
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
                  <th>Domain</th>
                  <th>Topic</th>
                  <th>Subtopic</th>
                  <th>Skill</th>
                  <th>Difficulty</th>
                  <th>Status</th>
                  <th>Created By</th>
                  <th>Assigned / Reviewed</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {questions.map((question) => (
                  <tr key={question.id} className={selectedIds.includes(question.id) ? "selected" : ""}>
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
                    <td className="qm-question-cell">{question.question_text}</td>
                    <td>{question.correct_answers || question.correct_answer || "-"}</td>
                    <td>{question.subject || "-"}</td>
                    <td>{question.domain || "-"}</td>
                    <td>{question.topic || "-"}</td>
                    <td>{question.subtopic || "-"}</td>
                    <td>{question.skill || "-"}</td>
                    <td>{question.difficulty || "-"}</td>
                    <td>
                      <span className={`qm-pill ${STATUS_PILL[question.status] || "neutral"}`}>
                        {question.status}
                      </span>
                    </td>
                    <td>{question.created_by || "-"}</td>
                    <td>{question.assigned_to || question.reviewed_by || "-"}</td>
                    <td>
                      <div className="qm-actions">
                        <button className="qm-btn small" type="button" onClick={() => setViewing(question)}>
                          View
                        </button>
                        {canEditQuestion(question, currentUser) && (
                          <button className="qm-btn small" type="button" onClick={() => onEdit?.(question)}>
                            Edit
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {viewing && <ViewQuestionModal question={viewing} onClose={() => setViewing(null)} />}
    </div>
  );
}
