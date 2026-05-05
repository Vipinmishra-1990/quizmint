import React, { useEffect, useState } from "react";
import { listQuestions } from "../api/questionApi";
import QuestionTable from "./QuestionTable";

export default function SubmittedQuestions({ refreshKey, onChanged }) {
  const [questions, setQuestions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    listQuestions({ status: "Submitted" })
      .then((data) => alive && setQuestions(data))
      .catch((err) => alert(err?.response?.data?.detail || err.message))
      .finally(() => alive && setLoading(false));
    return () => { alive = false; };
  }, [refreshKey]);

  return (
    <QuestionTable
      title="Submitted Questions"
      status="Submitted"
      questions={questions}
      loading={loading}
      onChanged={onChanged}
    />
  );
}
