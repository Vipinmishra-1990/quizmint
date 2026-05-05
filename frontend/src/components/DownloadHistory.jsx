import React, { useEffect, useMemo, useState } from "react";
import { listDownloads } from "../api/questionApi";

function formatTimestamp(value) {
  if (!value) return "-";
  try {
    const date = new Date(value);
    return date.toLocaleString();
  } catch {
    return value;
  }
}

function formatFilters(json) {
  if (!json) return "—";
  try {
    const parsed = typeof json === "string" ? JSON.parse(json) : json;
    const entries = Object.entries(parsed);
    if (!entries.length) return "All questions";
    return entries.map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(",") : value}`).join(" · ");
  } catch {
    return String(json);
  }
}

export default function DownloadHistory({ refreshKey }) {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError("");
    listDownloads(200)
      .then((data) => alive && setRows(data))
      .catch((err) => alive && setError(err?.response?.data?.detail || err.message))
      .finally(() => alive && setLoading(false));
    return () => { alive = false; };
  }, [refreshKey]);

  const totals = useMemo(() => {
    const summary = { excel: 0, pdf: 0, total_questions: 0 };
    rows.forEach((row) => {
      if (row.file_format === "excel") summary.excel += 1;
      else if (row.file_format === "pdf") summary.pdf += 1;
      summary.total_questions += row.question_count || 0;
    });
    return summary;
  }, [rows]);

  return (
    <section className="qm-panel">
      <div className="qm-section-title">
        <h2>Download History</h2>
        <span>Audit log of every Excel and PDF export.</span>
      </div>

      {error && <div className="qm-alert error">{error}</div>}

      <div className="qm-live-kpi-grid">
        <div className="qm-live-kpi"><span>Total Exports</span><strong>{rows.length}</strong></div>
        <div className="qm-live-kpi"><span>Excel Files</span><strong>{totals.excel}</strong></div>
        <div className="qm-live-kpi"><span>PDF Files</span><strong>{totals.pdf}</strong></div>
        <div className="qm-live-kpi"><span>Total Questions Exported</span><strong>{totals.total_questions}</strong></div>
      </div>

      {loading ? (
        <div className="qm-empty">Loading download history...</div>
      ) : !rows.length ? (
        <div className="qm-empty">No downloads recorded yet. Export an Excel or PDF to populate this log.</div>
      ) : (
        <div className="qm-table-wrap">
          <table className="qm-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>When</th>
                <th>Format</th>
                <th>Exported By</th>
                <th>Question Count</th>
                <th>Filter Snapshot</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>{row.id}</td>
                  <td>{formatTimestamp(row.created_at)}</td>
                  <td>
                    <span className={`qm-pill ${row.file_format === "pdf" ? "info" : "success"}`}>
                      {row.file_format?.toUpperCase()}
                    </span>
                  </td>
                  <td>{row.exported_by || <span className="qm-muted">Anonymous</span>}</td>
                  <td>{row.question_count}</td>
                  <td className="qm-question-cell qm-muted">{formatFilters(row.filters_json)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
