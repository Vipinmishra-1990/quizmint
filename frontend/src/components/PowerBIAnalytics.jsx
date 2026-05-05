import React, { useEffect, useMemo, useState } from "react";
import { getPowerBIAnalytics } from "../api/questionApi";

const emptyAnalytics = {
  domain_wise_questions: [],
  subject_wise_questions: [],
  question_status_summary: { total: 0, draft: 0, submitted: 0, approved: 0, rejected: 0 },
  monthly_uploads: [],
  reviewer_productivity: [],
};

const colors = ["#286447", "#c99a2e", "#2563a8", "#168258", "#c2413b", "#7c3aed", "#0f766e"];

function BarList({ title, rows, labelKey, valueKey = "total" }) {
  const max = Math.max(...rows.map((row) => row[valueKey] || 0), 1);
  return (
    <section className="qm-bi-card">
      <div className="qm-card-heading">
        <h3>{title}</h3>
        <span>{rows.length} item{rows.length === 1 ? "" : "s"}</span>
      </div>
      {!rows.length ? (
        <div className="qm-empty compact">No data yet.</div>
      ) : (
        <div className="qm-bi-bars">
          {rows.slice(0, 8).map((row, index) => (
            <div key={`${row[labelKey]}-${index}`} className="qm-bi-bar-row">
              <div className="qm-bi-bar-label">
                <span>{row[labelKey] || "Unspecified"}</span>
                <strong>{row[valueKey] || 0}</strong>
              </div>
              <div className="qm-bi-bar-track">
                <i
                  style={{
                    width: `${((row[valueKey] || 0) / max) * 100}%`,
                    background: colors[index % colors.length],
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function StatusSummary({ status }) {
  const rows = [
    { label: "Approved", value: status.approved || 0, color: "#168258" },
    { label: "Draft", value: status.draft || 0, color: "#64748b" },
    { label: "Submitted", value: status.submitted || 0, color: "#2563a8" },
    { label: "Rejected", value: status.rejected || 0, color: "#c2413b" },
  ];
  const total = status.total || 0;
  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  let running = 0;

  return (
    <section className="qm-bi-card">
      <div className="qm-card-heading">
        <h3>Question Status Summary</h3>
        <span>{total} questions</span>
      </div>
      <div className="qm-bi-status-layout">
        <svg className="qm-donut" viewBox="0 0 120 120" role="img" aria-label="Question status summary">
          <circle cx="60" cy="60" r={radius} fill="none" stroke="#e5ece5" strokeWidth="16" />
          {rows.map((row) => {
            const length = total ? (row.value / total) * circumference : 0;
            const rotation = (running / circumference) * 360 - 90;
            running += length;
            return (
              <circle
                key={row.label}
                cx="60"
                cy="60"
                r={radius}
                fill="none"
                stroke={row.color}
                strokeWidth="16"
                strokeDasharray={`${length} ${circumference - length}`}
                strokeLinecap="round"
                transform={`rotate(${rotation} 60 60)`}
              />
            );
          })}
          <text x="60" y="56" textAnchor="middle" className="qm-donut-number">{total}</text>
          <text x="60" y="72" textAnchor="middle" className="qm-donut-label">Total</text>
        </svg>
        <div className="qm-bi-status-list">
          {rows.map((row) => (
            <div key={row.label}>
              <i style={{ background: row.color }} />
              <span>{row.label}</span>
              <strong>{row.value}</strong>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function ReviewerTable({ rows }) {
  return (
    <section className="qm-bi-card wide">
      <div className="qm-card-heading">
        <h3>Reviewer Productivity</h3>
        <span>Reviewed question movement by reviewer</span>
      </div>
      {!rows.length ? (
        <div className="qm-empty compact">No reviewer activity yet.</div>
      ) : (
        <div className="qm-table-wrap">
          <table className="qm-table">
            <thead>
              <tr>
                <th>Reviewer</th>
                <th>Total Reviewed</th>
                <th>Approved</th>
                <th>Rejected</th>
                <th>Submitted</th>
                <th>Draft</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.reviewed_by}>
                  <td>{row.reviewed_by}</td>
                  <td>{row.total_reviewed}</td>
                  <td>{row.approved}</td>
                  <td>{row.rejected}</td>
                  <td>{row.submitted}</td>
                  <td>{row.draft}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function PowerBIAnalytics({ refreshKey }) {
  const [analytics, setAnalytics] = useState(emptyAnalytics);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const reportUrl = import.meta.env.VITE_POWERBI_REPORT_URL || "";

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError("");
    getPowerBIAnalytics()
      .then((data) => alive && setAnalytics(data))
      .catch((err) => alive && setError(err?.response?.data?.detail || err.message))
      .finally(() => alive && setLoading(false));
    return () => { alive = false; };
  }, [refreshKey]);

  const totalCards = useMemo(() => {
    const status = analytics.question_status_summary;
    return [
      { label: "Domains", value: analytics.domain_wise_questions.length },
      { label: "Subjects", value: analytics.subject_wise_questions.length },
      { label: "Monthly Upload Points", value: analytics.monthly_uploads.length },
      { label: "Reviewed Questions", value: analytics.reviewer_productivity.reduce((sum, row) => sum + (row.total_reviewed || 0), 0) },
      { label: "Total Questions", value: status.total || 0 },
    ];
  }, [analytics]);

  return (
    <div className="qm-stack qm-powerbi">
      <section className="qm-dashboard-hero">
        <div>
          <p>Power BI Analytics</p>
          <h2>QuizMint Analytics Tab</h2>
          <span>Domain, subject, workflow, upload, and reviewer productivity insights.</span>
        </div>
        <div className="qm-filter-chip">{loading ? "Refreshing..." : "Analytics ready"}</div>
      </section>

      {error && <div className="qm-alert error">{error}</div>}

      {reportUrl && (
        <section className="qm-panel">
          <div className="qm-section-title">
            <h2>Embedded Power BI Report</h2>
            <span>Loaded from VITE_POWERBI_REPORT_URL</span>
          </div>
          <iframe className="qm-powerbi-frame" title="QuizMint Power BI Report" src={reportUrl} allowFullScreen />
        </section>
      )}

      <section className="qm-bi-kpis">
        {totalCards.map((card) => (
          <div key={card.label} className="qm-live-kpi">
            <span>{card.label}</span>
            <strong>{card.value}</strong>
          </div>
        ))}
      </section>

      {loading ? (
        <div className="qm-empty">Loading Power BI analytics...</div>
      ) : (
        <>
          <section className="qm-bi-grid">
            <BarList title="Domain-wise Questions" rows={analytics.domain_wise_questions} labelKey="domain" />
            <BarList title="Subject-wise Questions" rows={analytics.subject_wise_questions} labelKey="subject" />
            <StatusSummary status={analytics.question_status_summary} />
            <BarList title="Monthly Uploads" rows={analytics.monthly_uploads} labelKey="month" />
          </section>
          <ReviewerTable rows={analytics.reviewer_productivity} />
        </>
      )}
    </div>
  );
}
