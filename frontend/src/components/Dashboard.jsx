import React, { useEffect, useMemo, useState } from "react";
import {
  bulkApprove,
  bulkAssign,
  bulkReject,
  bulkSubmit,
  bulkStatus,
  exportQuestionsExcel,
  exportQuestionsPDF,
  getDashboardSummary,
  getQuestions,
} from "../api/questionApi";

const emptySummary = {
  overall: {
    total: 0,
    uploaded: 0,
    draft: 0,
    submitted_for_review: 0,
    assigned_for_review: 0,
    under_review: 0,
    approved: 0,
    rejected: 0,
    sent_back: 0,
    duplicate: 0,
    submitted: 0,
    locked: 0,
  },
  kpis: {
    total_domains: 0,
    total_subjects: 0,
    total_class_levels: 0,
    total_questions: 0,
  },
  domain_wise: [],
  domain_breakdown: [],
  summary_rows: [],
  subject_wise: [],
  class_level_wise: [],
  difficulty_wise: [],
  question_type_wise: [],
  approved_bank: {
    subject_wise_approved: [],
    topic_wise_approved: [],
    skill_wise_approved: [],
  },
};

const EMPTY_FILTERS = {
  domain: "",
  class_level: "",
  subject: "",
  topic: "",
  subtopic: "",
  skill: "",
  status: "",
  difficulty: "",
  question_type: "",
  keyword: "",
};

const chartColors = ["#286447", "#c99a2e", "#2563a8", "#168258", "#c2413b", "#7c3aed", "#0f766e", "#ea580c"];

function userRole(user) {
  return user?.role_name || "Viewer";
}

function sameStatus(questions) {
  if (!questions.length) return "";
  const status = questions[0].status;
  return questions.every((question) => question.status === status) ? status : "Mixed";
}

function cleanFilters(filters) {
  const cleaned = {};
  Object.entries(filters).forEach(([key, value]) => {
    if (value && value !== "Unspecified") cleaned[key] = value;
  });
  return cleaned;
}

function display(value) {
  return value || "Unspecified";
}

function isDeepEnough(filters) {
  return Boolean(
    filters.skill ||
    filters.subtopic ||
    (filters.domain && filters.class_level && filters.subject && filters.topic)
  );
}

function chartConfig(filters) {
  if (filters.subtopic) return { key: "skill", title: "Skill-wise Question Count" };
  if (filters.topic) return { key: "subtopic", title: "Subtopic-wise Question Count" };
  if (filters.domain && filters.class_level && filters.subject) return { key: "topic", title: "Topic-wise Question Count" };
  if (filters.domain && filters.class_level) return { key: "subject", title: "Subject-wise Question Count" };
  if (filters.domain) return { key: "class_level", title: "Class-wise Question Count" };
  return { key: "domain", title: "Domain-wise Question Count" };
}

function groupRows(rows, key) {
  const grouped = {};
  rows.forEach((row) => {
    const label = display(row[key]);
    grouped[label] = (grouped[label] || 0) + (row.total || 0);
  });
  return Object.entries(grouped)
    .map(([label, total]) => ({ label, total }))
    .sort((a, b) => b.total - a.total);
}

function KpiCard({ label, value }) {
  return (
    <div className="qm-live-kpi">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function LiveDonutChart({ title, rows, onDrill }) {
  const total = rows.reduce((sum, item) => sum + item.total, 0);
  const radius = 46;
  const circumference = 2 * Math.PI * radius;
  let running = 0;

  return (
    <section className="qm-analytics-card qm-live-chart-card">
      <div className="qm-card-heading">
        <h3>{title}</h3>
        <span>{total} questions</span>
      </div>
      {!rows.length ? (
        <div className="qm-empty compact">No chart data for the current filters.</div>
      ) : (
        <div className="qm-live-chart-layout">
          <svg className="qm-donut" viewBox="0 0 124 124" role="img" aria-label={title}>
            <circle cx="62" cy="62" r={radius} fill="none" stroke="#e5ece5" strokeWidth="16" />
            {rows.slice(0, 8).map((row, index) => {
              const length = total ? (row.total / total) * circumference : 0;
              const rotation = (running / circumference) * 360 - 90;
              running += length;
              return (
                <circle
                  key={row.label}
                  cx="62"
                  cy="62"
                  r={radius}
                  fill="none"
                  stroke={chartColors[index % chartColors.length]}
                  strokeWidth="16"
                  strokeDasharray={`${length} ${circumference - length}`}
                  strokeLinecap="round"
                  transform={`rotate(${rotation} 62 62)`}
                />
              );
            })}
            <text x="62" y="58" textAnchor="middle" className="qm-donut-number">{total}</text>
            <text x="62" y="74" textAnchor="middle" className="qm-donut-label">Questions</text>
          </svg>

          <div className="qm-live-legend">
            {rows.slice(0, 8).map((row, index) => (
              <button key={row.label} type="button" onClick={() => onDrill(row.label)}>
                <i style={{ background: chartColors[index % chartColors.length] }} />
                <span>{row.label}</span>
                <strong>{row.total}</strong>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

function FilterBar({ filters, onChange, onReset, onView }) {
  return (
    <section className="qm-panel qm-filter-panel">
      <div className="qm-section-title">
        <h2>Live Dashboard Filters</h2>
        <span>KPI cards, chart, table, and question counts update as filters change.</span>
      </div>
      <div className="qm-filter-grid">
        <label>Domain<input name="domain" value={filters.domain} onChange={onChange} placeholder="Computer Skills" /></label>
        <label>Class / Level<input name="class_level" value={filters.class_level} onChange={onChange} placeholder="Class 10, Beginner..." /></label>
        <label>Subject<input name="subject" value={filters.subject} onChange={onChange} placeholder="Computer Fundamentals" /></label>
        <label>Topic<input name="topic" value={filters.topic} onChange={onChange} placeholder="MS Office" /></label>
        <label>Subtopic<input name="subtopic" value={filters.subtopic} onChange={onChange} placeholder="MS Excel" /></label>
        <label>Skill<input name="skill" value={filters.skill} onChange={onChange} placeholder="Formula Usage" /></label>
        <label>
          Status
          <select name="status" value={filters.status} onChange={onChange}>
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
          Difficulty
          <select name="difficulty" value={filters.difficulty} onChange={onChange}>
            <option value="">Any</option>
            <option>Easy</option>
            <option>Medium</option>
            <option>Difficult</option>
            <option>Hard</option>
          </select>
        </label>
        <label>
          Question Type
          <select name="question_type" value={filters.question_type} onChange={onChange}>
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
        <label>Keyword Search<input name="keyword" value={filters.keyword} onChange={onChange} placeholder="Excel, formula, shortcut..." /></label>
      </div>
      <div className="qm-filter-actions">
        <button className="qm-btn primary" type="button" onClick={onView}>View Questions</button>
        <button className="qm-btn ghost" type="button" onClick={onReset}>Reset Filters</button>
      </div>
    </section>
  );
}

function SummaryTable({ rows, activeRow, onPick }) {
  return (
    <section className="qm-panel">
      <div className="qm-section-title">
        <h2>Interactive Summary Table</h2>
        <span>Click a row to drill into that exact question pool.</span>
      </div>
      {!rows.length ? (
        <div className="qm-empty">No summary rows found for the current filters.</div>
      ) : (
        <div className="qm-table-wrap">
          <table className="qm-table qm-click-table">
            <thead>
              <tr>
                <th>Domain</th>
                <th>Class / Level</th>
                <th>Subject</th>
                <th>Topic</th>
                <th>Subtopic</th>
                <th>Skill</th>
                <th>Total Questions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const key = `${row.domain}|${row.class_level}|${row.subject}|${row.topic}|${row.subtopic}|${row.skill}`;
                const activeKey = activeRow && `${activeRow.domain}|${activeRow.class_level}|${activeRow.subject}|${activeRow.topic}|${activeRow.subtopic}|${activeRow.skill}`;
                return (
                  <tr key={key} className={key === activeKey ? "selected" : ""} onClick={() => onPick(row)}>
                    <td>{display(row.domain)}</td>
                    <td>{display(row.class_level)}</td>
                    <td>{display(row.subject)}</td>
                    <td>{display(row.topic)}</td>
                    <td>{display(row.subtopic)}</td>
                    <td>{display(row.skill)}</td>
                    <td>{row.total}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function QuestionPool({ questions, loading, selectedIds, onToggleOne, onToggleAll }) {
  const allSelected = questions.length > 0 && selectedIds.length === questions.length;
  if (loading) return <div className="qm-empty">Loading question pool...</div>;
  if (!questions.length) return <div className="qm-empty">No questions found for this drilldown.</div>;

  return (
    <div className="qm-table-wrap">
      <table className="qm-table">
        <thead>
          <tr>
            <th className="qm-check-cell"><input type="checkbox" checked={allSelected} onChange={onToggleAll} /></th>
            <th>Question Text</th>
            <th>Question Type</th>
            <th>Domain</th>
            <th>Class / Level</th>
            <th>Subject</th>
            <th>Topic</th>
            <th>Subtopic</th>
            <th>Skill</th>
            <th>Difficulty</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {questions.map((question) => (
            <tr key={question.id}>
              <td className="qm-check-cell">
                <input
                  type="checkbox"
                  checked={selectedIds.includes(question.id)}
                  onChange={() => onToggleOne(question.id)}
                />
              </td>
              <td className="qm-question-cell">{question.question_text}</td>
              <td><span className="qm-pill neutral">{question.question_type}</span></td>
              <td>{question.domain || "-"}</td>
              <td>{question.class_level || "-"}</td>
              <td>{question.subject || "-"}</td>
              <td>{question.topic || "-"}</td>
              <td>{question.subtopic || "-"}</td>
              <td>{question.skill || "-"}</td>
              <td>{question.difficulty || "-"}</td>
              <td><span className="qm-pill info">{question.status}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Dashboard({ refreshKey, currentUser }) {
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [summary, setSummary] = useState(emptySummary);
  const [loadingSummary, setLoadingSummary] = useState(true);
  const [questionFilters, setQuestionFilters] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [loadingQuestions, setLoadingQuestions] = useState(false);
  const [selectedIds, setSelectedIds] = useState([]);
  const [activeRow, setActiveRow] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    setLoadingSummary(true);
    setError("");
    getDashboardSummary(filters)
      .then((data) => alive && setSummary(data))
      .catch((err) => alive && setError(err?.response?.data?.detail || err.message))
      .finally(() => alive && setLoadingSummary(false));
    return () => { alive = false; };
  }, [filters, refreshKey]);

  useEffect(() => {
    if (!questionFilters) return undefined;
    let alive = true;
    setLoadingQuestions(true);
    setError("");
    getQuestions(questionFilters)
      .then((data) => {
        if (!alive) return;
        setQuestions(data);
        setSelectedIds([]);
      })
      .catch((err) => alive && setError(err?.response?.data?.detail || err.message))
      .finally(() => alive && setLoadingQuestions(false));
    return () => { alive = false; };
  }, [questionFilters, refreshKey]);

  const currentChart = chartConfig(filters);
  const chartRows = useMemo(
    () => groupRows(summary.summary_rows || [], currentChart.key),
    [summary.summary_rows, currentChart.key]
  );

  function changeFilter(event) {
    const next = { ...filters, [event.target.name]: event.target.value };
    setFilters(next);
    setActiveRow(null);
    setSelectedIds([]);
    setMessage("");
    if (isDeepEnough(next)) {
      setQuestionFilters(cleanFilters(next));
    } else {
      setQuestionFilters(null);
      setQuestions([]);
    }
  }

  function resetFilters() {
    setFilters(EMPTY_FILTERS);
    setActiveRow(null);
    setQuestionFilters(null);
    setQuestions([]);
    setSelectedIds([]);
    setMessage("");
  }

  function drillChart(label) {
    if (label === "Unspecified") return;
    const next = { ...filters, [currentChart.key]: label };
    setFilters(next);
    setActiveRow(null);
    setSelectedIds([]);
    if (isDeepEnough(next)) {
      setQuestionFilters(cleanFilters(next));
    }
  }

  function pickRow(row) {
    const nextFilters = cleanFilters({
      ...filters,
      domain: row.domain,
      class_level: row.class_level,
      subject: row.subject,
      topic: row.topic,
      subtopic: row.subtopic,
      skill: row.skill,
    });
    setActiveRow(row);
    setFilters({ ...EMPTY_FILTERS, ...nextFilters });
    setQuestionFilters(nextFilters);
    setMessage("");
  }

  function viewQuestions() {
    setActiveRow(null);
    setQuestionFilters(cleanFilters(filters));
    setMessage("");
  }

  function toggleOne(id) {
    setSelectedIds((current) => current.includes(id) ? current.filter((item) => item !== id) : [...current, id]);
  }

  function toggleAll() {
    setSelectedIds((current) => current.length === questions.length ? [] : questions.map((question) => question.id));
  }

  async function moveSelected(newStatus, actionLabel = "updated") {
    if (!selectedIds.length) {
      setMessage("Select at least one question.");
      return;
    }
    try {
      const result = await bulkStatus(selectedIds, newStatus, currentUser?.email);
      const failed = result.failed_items?.length || 0;
      setMessage(`${result.updated_count} ${actionLabel}. ${failed} failed due to workflow rules.`);
      if (questionFilters) setQuestionFilters({ ...questionFilters });
      setFilters({ ...filters });
    } catch (err) {
      setMessage(err?.response?.data?.detail || err.message);
    }
  }

  async function bulkAssignSelected() {
    if (!selectedIds.length) {
      setMessage("Select at least one question.");
      return;
    }
    const assignedTo = window.prompt("Assign reviewer email", "");
    if (!assignedTo?.trim()) {
      setMessage("Reviewer email is required.");
      return;
    }
    try {
      const result = await bulkAssign(selectedIds, assignedTo.trim(), `Dashboard bulk assign to ${assignedTo.trim()}`);
      const failed = result.failed_items?.length || 0;
      setMessage(`${result.updated_count} assigned. ${failed} failed.`);
      if (questionFilters) setQuestionFilters({ ...questionFilters });
      setFilters({ ...filters });
    } catch (err) {
      setMessage(err?.response?.data?.detail || err.message);
    }
  }

  async function bulkApproveSelected() {
    try {
      const result = await bulkApprove(selectedIds, currentUser?.email);
      const failed = result.failed_items?.length || 0;
      setMessage(`${result.updated_count} approved. ${failed} failed.`);
      if (questionFilters) setQuestionFilters({ ...questionFilters });
      setFilters({ ...filters });
    } catch (err) {
      setMessage(err?.response?.data?.detail || err.message);
    }
  }

  async function bulkRejectSelected() {
    const comment = window.prompt("Bulk reject comment", "");
    if (!comment?.trim()) {
      setMessage("Comment is required.");
      return;
    }
    try {
      const result = await bulkReject(selectedIds, comment.trim());
      const failed = result.failed_items?.length || 0;
      setMessage(`${result.updated_count} rejected. ${failed} failed.`);
      if (questionFilters) setQuestionFilters({ ...questionFilters });
      setFilters({ ...filters });
    } catch (err) {
      setMessage(err?.response?.data?.detail || err.message);
    }
  }

  async function bulkSubmitSelected() {
    try {
      const result = await bulkSubmit(selectedIds, currentUser?.email);
      const failed = result.failed_items?.length || 0;
      setMessage(`${result.updated_count} submitted. ${failed} failed.`);
      if (questionFilters) setQuestionFilters({ ...questionFilters });
      setFilters({ ...filters });
    } catch (err) {
      setMessage(err?.response?.data?.detail || err.message);
    }
  }

  const poolExportFilters = questionFilters || cleanFilters(filters);
  const selectedQuestions = questions.filter((question) => selectedIds.includes(question.id));
  const selectedStatus = sameStatus(selectedQuestions);

  function workflowActions() {
    const role = userRole(currentUser);
    const canAssign = role === "Super Admin" || role === "Content Manager";
    const canReview = role === "Super Admin" || role === "Reviewer";
    const canFinalSubmit = role === "Super Admin" || role === "QA Lead";
    if (!questionFilters || !selectedIds.length) return null;
    if (selectedStatus === "Mixed") {
      return <span className="qm-muted">Select one status at a time</span>;
    }
    if (selectedStatus === "Uploaded") {
      return (
        <button className="qm-btn ghost" type="button" onClick={() => moveSelected("Draft", "moved to Draft")}>
          Keep Selected
        </button>
      );
    }
    if (selectedStatus === "Draft") {
      return canAssign ? <button className="qm-btn primary" type="button" onClick={bulkAssignSelected}>Assign Selected</button> : null;
    }
    if (selectedStatus === "Submitted for Review") {
      return canAssign ? <button className="qm-btn primary" type="button" onClick={bulkAssignSelected}>Assign Selected</button> : null;
    }
    if (selectedStatus === "Under Review") {
      return canReview ? (
        <>
          <button className="qm-btn success" type="button" onClick={bulkApproveSelected}>Approve Selected</button>
          <button className="qm-btn danger" type="button" onClick={bulkRejectSelected}>Reject Selected</button>
        </>
      ) : null;
    }
    if (selectedStatus === "Approved") {
      return canFinalSubmit ? <button className="qm-btn primary" type="button" onClick={bulkSubmitSelected}>Submit Selected</button> : null;
    }
    return null;
  }

  return (
    <div className="qm-stack qm-dashboard">
      <section className="qm-dashboard-hero">
        <div>
          <p>QuizMint Analytics</p>
          <h2>Question Navigation Dashboard</h2>
          <span>{loadingSummary ? "Refreshing live analytics..." : `${summary.kpis.total_questions} questions in current view`}</span>
        </div>
        <div className="qm-filter-chip">Live dashboard</div>
      </section>

      {error && <div className="qm-alert error">{error}</div>}

      <section className="qm-live-kpi-grid">
        <KpiCard label="Total No. of Domains" value={summary.kpis.total_domains} />
        <KpiCard label="Total No. of Subjects" value={summary.kpis.total_subjects} />
        <KpiCard label="Total No. of Classes / Levels" value={summary.kpis.total_class_levels} />
        <KpiCard label="Total No. of Questions" value={summary.kpis.total_questions} />
      </section>

      <section className="qm-status-strip">
        <div className="qm-status-pill warning">
          <span>Uploaded (review)</span>
          <strong>{summary.overall.uploaded || 0}</strong>
        </div>
        <div className="qm-status-pill neutral">
          <span>Draft</span>
          <strong>{summary.overall.draft || 0}</strong>
        </div>
        <div className="qm-status-pill warning">
          <span>Submitted for Review</span>
          <strong>{summary.overall.submitted_for_review || 0}</strong>
        </div>
        <div className="qm-status-pill info">
          <span>Assigned</span>
          <strong>{summary.overall.assigned_for_review || 0}</strong>
        </div>
        <div className="qm-status-pill info">
          <span>Under Review</span>
          <strong>{summary.overall.under_review || 0}</strong>
        </div>
        <div className="qm-status-pill info">
          <span>Approved</span>
          <strong>{summary.overall.approved || 0}</strong>
        </div>
        <div className="qm-status-pill success">
          <span>Submitted (final)</span>
          <strong>{summary.overall.submitted || 0}</strong>
        </div>
        <div className="qm-status-pill danger">
          <span>Rejected</span>
          <strong>{summary.overall.rejected || 0}</strong>
        </div>
        <div className="qm-status-pill warning">
          <span>Sent Back</span>
          <strong>{summary.overall.sent_back || 0}</strong>
        </div>
        <div className="qm-status-pill danger">
          <span>Duplicate</span>
          <strong>{summary.overall.duplicate || 0}</strong>
        </div>
      </section>

      <FilterBar filters={filters} onChange={changeFilter} onReset={resetFilters} onView={viewQuestions} />

      <LiveDonutChart title={currentChart.title} rows={chartRows} onDrill={drillChart} />

      {loadingSummary ? (
        <div className="qm-empty">Loading real-time summary table...</div>
      ) : (
        <SummaryTable rows={summary.summary_rows || []} activeRow={activeRow} onPick={pickRow} />
      )}

      <section className="qm-panel">
        <div className="qm-table-header">
          <div className="qm-section-title">
            <h2>Question Pool</h2>
            <span>
              {!questionFilters
                ? "Click a summary row, drill down, or click View Questions."
                : `${questions.length} question${questions.length === 1 ? "" : "s"} loaded, ${selectedIds.length} selected`}
            </span>
          </div>
          <div className="qm-actions">
            <a className="qm-btn success" href={exportQuestionsExcel(poolExportFilters)}>Export Filtered Excel</a>
            <a className="qm-btn primary" href={exportQuestionsPDF(poolExportFilters)}>Export Filtered PDF</a>
            {workflowActions()}
          </div>
        </div>

        {message && <div className="qm-alert info">{message}</div>}

        {!questionFilters ? (
          <div className="qm-empty">No question pool loaded yet. This keeps the dashboard fast until you drill into the bank.</div>
        ) : (
          <QuestionPool
            questions={questions}
            loading={loadingQuestions}
            selectedIds={selectedIds}
            onToggleOne={toggleOne}
            onToggleAll={toggleAll}
          />
        )}
      </section>
    </div>
  );
}
