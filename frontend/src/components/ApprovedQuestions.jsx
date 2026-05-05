import React, { useEffect, useState } from "react";
import { listQuestions } from "../api/questionApi";
import QuestionTable from "./QuestionTable";

export default function ApprovedQuestions({ refreshKey, onChanged }) {
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    listQuestions({ status: "Approved" })
      .then((data) => alive && setQuestions(data))
      .catch((err) => alert(err?.response?.data?.detail || err.message))
      .finally(() => alive && setLoading(false));
    return () => { alive = false; };
  }, [refreshKey]);

  return (
    <QuestionTable
      title="Approved Questions"
      status="Approved"
      questions={questions}
      loading={loading}
      onChanged={onChanged}
    />
  );
}
