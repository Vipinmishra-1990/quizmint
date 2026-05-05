import React, { useEffect, useState } from "react";
import { listAuditLogs, listMovementLogs } from "../api/questionApi";

export function MovementHistory({ refreshKey }) {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    setError("");
    listMovementLogs()
      .then(setRows)
      .catch((err) => setError(err?.response?.data?.detail || err.message));
  }, [refreshKey]);

  return (
    <section className="qm-panel">
      <div className="qm-section-title">
        <h2>Movement History</h2>
        <span>{rows.length} latest movement log{rows.length === 1 ? "" : "s"}</span>
      </div>
      {error && <div className="qm-alert error">{error}</div>}
      <div className="qm-table-wrap">
        <table className="qm-table">
          <thead>
            <tr>
              <th>Question</th>
              <th>From</th>
              <th>To</th>
              <th>Moved By</th>
              <th>Comment</th>
              <th>Moved At</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td>#{row.question_id}</td>
                <td>{row.from_status}</td>
                <td>{row.to_status}</td>
                <td>{row.moved_by || "-"}</td>
                <td>{row.comment || "-"}</td>
                <td>{row.moved_at ? new Date(row.moved_at).toLocaleString() : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function AuditLogs({ refreshKey }) {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    setError("");
    listAuditLogs()
      .then(setRows)
      .catch((err) => setError(err?.response?.data?.detail || err.message));
  }, [refreshKey]);

  return (
    <section className="qm-panel">
      <div className="qm-section-title">
        <h2>Audit Logs</h2>
        <span>{rows.length} latest audit event{rows.length === 1 ? "" : "s"}</span>
      </div>
      {error && <div className="qm-alert error">{error}</div>}
      <div className="qm-table-wrap">
        <table className="qm-table">
          <thead>
            <tr>
              <th>User ID</th>
              <th>Action</th>
              <th>Entity</th>
              <th>Old Value</th>
              <th>New Value</th>
              <th>Time</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td>{row.user_id || "-"}</td>
                <td>{row.action}</td>
                <td>{row.entity_type} #{row.entity_id || "-"}</td>
                <td className="qm-log-cell">{row.old_value || "-"}</td>
                <td className="qm-log-cell">{row.new_value || "-"}</td>
                <td>{row.timestamp ? new Date(row.timestamp).toLocaleString() : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
