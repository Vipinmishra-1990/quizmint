import React, { useEffect, useState } from "react";
import { listQuestions } from "../api/questionApi";
import QuestionTable from "./QuestionTable";

export default function WorkflowQueue({
  title,
  filters,
  currentUser,
  refreshKey,
  onChanged,
  onEdit,
  users = [],
}) {
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError("");
    listQuestions(filters)
      .then((data) => alive && setQuestions(data))
      .catch((err) => alive && setError(err?.response?.data?.detail || err.message))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [JSON.stringify(filters), refreshKey]);

  return (
    <div className="qm-stack">
      {error && <div className="qm-alert error">{error}</div>}
      <QuestionTable
        title={title}
        status={filters.status || "All"}
        questions={questions}
        loading={loading}
        onChanged={onChanged}
        onEdit={onEdit}
        currentUser={currentUser}
        users={users}
      />
    </div>
  );
}
