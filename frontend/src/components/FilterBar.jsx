import React, { useState } from "react";

const EMPTY = {
  keyword: "",
  subject: "",
  topic: "",
  difficulty: "",
  question_type: "",
  class_level: "",
  skill: "",
  tags: "",
  status: "",
};

export default function FilterBar({ onFilter }) {
  const [filters, setFilters] = useState(EMPTY);

  function change(event) {
    setFilters({ ...filters, [event.target.name]: event.target.value });
  }

  function clear() {
    setFilters(EMPTY);
    onFilter?.(EMPTY);
  }

  return (
    <section className="qm-panel">
      <div className="qm-section-title">
        <h2>Search and Filter</h2>
        <span>Use filters when browsing the full question bank.</span>
      </div>
      <div className="qm-form-grid">
        <label>Keyword<input name="keyword" value={filters.keyword} onChange={change} /></label>
        <label>Subject<input name="subject" value={filters.subject} onChange={change} /></label>
        <label>Topic<input name="topic" value={filters.topic} onChange={change} /></label>
        <label>
          Difficulty
          <select name="difficulty" value={filters.difficulty} onChange={change}>
            <option value="">Any</option>
            <option>Easy</option>
            <option>Medium</option>
            <option>Hard</option>
          </select>
        </label>
        <label>
          Question Type
          <select name="question_type" value={filters.question_type} onChange={change}>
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
        <label>Class Level<input name="class_level" value={filters.class_level} onChange={change} /></label>
        <label>Skill<input name="skill" value={filters.skill} onChange={change} /></label>
        <label>Tags<input name="tags" value={filters.tags} onChange={change} /></label>
        <label>
          Status
          <select name="status" value={filters.status} onChange={change}>
            <option value="">Any</option>
            <option>Draft</option>
            <option>Submitted</option>
            <option>Approved</option>
            <option>Rejected</option>
          </select>
        </label>
      </div>
      <div className="qm-actions">
        <button className="qm-btn primary" type="button" onClick={() => onFilter?.(filters)}>Apply</button>
        <button className="qm-btn ghost" type="button" onClick={clear}>Clear</button>
      </div>
    </section>
  );
}
