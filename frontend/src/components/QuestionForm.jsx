import React, { useEffect, useMemo, useState } from "react";
import { createQuestion, resolveImageUrl, updateQuestion, uploadImage } from "../api/questionApi";

const EMPTY = {
  question_text: "",
  question_type: "MCQ-4",
  case_text: "",
  image_url: "",
  option_a: "",
  option_b: "",
  option_c: "",
  option_d: "",
  option_e: "",
  correct_answer: "",
  correct_answers: "",
  explanation: "",
  domain: "",
  subject: "",
  topic: "",
  subtopic: "",
  difficulty: "Easy",
  class_level: "",
  skill: "",
  tags: "",
  status: "Draft",
  created_by: "",
  reviewed_by: "",
};

const allowedImageTypes = [".jpg", ".jpeg", ".png", ".webp"];

export default function QuestionForm({ editing, onSaved, onCancel, currentUser }) {
  const [form, setForm] = useState(EMPTY);
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (editing) {
      const cleaned = { ...EMPTY };
      Object.keys(cleaned).forEach((key) => {
        cleaned[key] = editing[key] ?? "";
      });
      if (!cleaned.correct_answers && cleaned.correct_answer) {
        cleaned.correct_answers = cleaned.correct_answer;
      }
      setForm(cleaned);
      setImagePreview(editing.image_url ? resolveImageUrl(editing.image_url) : "");
    } else {
      setForm({ ...EMPTY, created_by: currentUser?.email || "" });
      setImagePreview("");
    }
    setImageFile(null);
    setError("");
  }, [editing, currentUser]);

  const type = form.question_type;
  const showCase = type === "CASE_STUDY";
  const showOptions = ["MCQ-4", "MCQ-5", "MULTI_SELECT", "CASE_STUDY", "TRUE_FALSE", "MATCHING"].includes(type);
  const showOptionE = type === "MCQ-5" || type === "CASE_STUDY";
  const showSingleAnswer = ["MCQ-4", "MCQ-5", "CASE_STUDY", "TRUE_FALSE"].includes(type);
  const showTextAnswer = type === "FILL_BLANK";
  const showMultiAnswer = type === "MULTI_SELECT" || type === "MATCHING";

  const imageNote = useMemo(() => allowedImageTypes.join(", "), []);

  function change(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  function chooseImage(event) {
    const file = event.target.files?.[0];
    setError("");
    if (!file) return;

    const lowerName = file.name.toLowerCase();
    if (!allowedImageTypes.some((extension) => lowerName.endsWith(extension))) {
      setError(`Unsupported image format. Use ${imageNote}.`);
      event.target.value = "";
      return;
    }

    setImageFile(file);
    setImagePreview(URL.createObjectURL(file));
  }

  function clearImage() {
    setImageFile(null);
    setImagePreview("");
    setForm({ ...form, image_url: "" });
  }

  function buildPayload(imageUrl) {
    const payload = {};
    Object.entries({ ...form, image_url: imageUrl }).forEach(([key, value]) => {
      payload[key] = value === "" ? null : value;
    });
    payload.question_text = form.question_text;
    payload.question_type = form.question_type;
    payload.status = editing ? form.status : "Draft";
    payload.correct_answers = form.correct_answers || form.correct_answer || "";
    payload.correct_answer = form.correct_answer || form.correct_answers || "";
    return payload;
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSaving(true);

    try {
      let finalImageUrl = form.image_url;
      if (imageFile) {
        const uploaded = await uploadImage(imageFile);
        finalImageUrl = uploaded.image_url;
      }

      const payload = buildPayload(finalImageUrl);
      if (editing?.id) {
        await updateQuestion(editing.id, payload);
      } else {
        await createQuestion(payload);
      }

      onSaved?.();
      if (!editing) {
        setForm(EMPTY);
        setImageFile(null);
        setImagePreview("");
      }
    } catch (err) {
      const message = err?.response?.data?.detail || err.message || "Save failed";
      setError(typeof message === "string" ? message : JSON.stringify(message));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="qm-panel" onSubmit={handleSubmit}>
      <div className="qm-section-title">
        <h2>{editing ? `Edit Question #${editing.id}` : "Add Question"}</h2>
        <span>{editing ? "Update the existing record" : "New questions are saved as Draft"}</span>
      </div>

      {error && <div className="qm-alert error">{error}</div>}

      <div className="qm-form-grid three">
        <label>
          Question Type
          <select name="question_type" value={form.question_type} onChange={change}>
            <option value="MCQ-4">MCQ-4</option>
            <option value="MCQ-5">MCQ-5</option>
            <option value="MULTI_SELECT">MULTI_SELECT</option>
            <option value="FILL_BLANK">FILL_BLANK</option>
            <option value="TRUE_FALSE">TRUE_FALSE</option>
            <option value="MATCHING">MATCHING</option>
            <option value="CASE_STUDY">CASE_STUDY</option>
          </select>
        </label>
        <label>
          Difficulty
          <select name="difficulty" value={form.difficulty} onChange={change}>
            <option>Easy</option>
            <option>Medium</option>
            <option>Hard</option>
          </select>
        </label>
        <label>
          Status
          <input name="status" value={form.status} readOnly />
        </label>
      </div>

      {showCase && (
        <label>
          Case Text
          <textarea name="case_text" rows={4} value={form.case_text} onChange={change} required />
        </label>
      )}

      <label>
        Question Text
        <textarea name="question_text" rows={3} value={form.question_text} onChange={change} required />
      </label>

      {showOptions && (
        <div className="qm-form-grid">
          <label>Option A<input name="option_a" value={form.option_a} onChange={change} /></label>
          <label>Option B<input name="option_b" value={form.option_b} onChange={change} /></label>
          <label>Option C<input name="option_c" value={form.option_c} onChange={change} /></label>
          <label>Option D<input name="option_d" value={form.option_d} onChange={change} /></label>
          {showOptionE && <label>Option E<input name="option_e" value={form.option_e} onChange={change} /></label>}
        </div>
      )}

      {showSingleAnswer && (
        <label>
          Correct Answer
          <select name="correct_answers" value={form.correct_answers} onChange={change} required>
            <option value="">Select answer</option>
            {type === "TRUE_FALSE" ? (
              <>
                <option>True</option>
                <option>False</option>
              </>
            ) : (
              <>
                <option>A</option>
                <option>B</option>
                <option>C</option>
                <option>D</option>
                {(type === "MCQ-5" || type === "CASE_STUDY") && <option>E</option>}
              </>
            )}
          </select>
        </label>
      )}

      {showMultiAnswer && (
        <label>
          Correct Answers
          <input
            name="correct_answers"
            placeholder={type === "MATCHING" ? "Word-Documents; Excel-Spreadsheets" : "A,C"}
            value={form.correct_answers}
            onChange={change}
            required
          />
        </label>
      )}

      {showTextAnswer && (
        <label>
          Acceptable Answer Text
          <input name="correct_answers" placeholder="answer or answer one, answer two" value={form.correct_answers} onChange={change} required />
        </label>
      )}

      <div className="qm-form-grid">
        <label>Domain<input name="domain" value={form.domain} onChange={change} placeholder="Computer Skills" /></label>
        <label>Subject<input name="subject" value={form.subject} onChange={change} required /></label>
        <label>Topic<input name="topic" value={form.topic} onChange={change} /></label>
        <label>Subtopic<input name="subtopic" value={form.subtopic} onChange={change} /></label>
        <label>Class Level<input name="class_level" value={form.class_level} onChange={change} /></label>
        <label>Skill<input name="skill" value={form.skill} onChange={change} /></label>
        <label>Tags<input name="tags" value={form.tags} onChange={change} /></label>
        <label>
          Created By
          <input name="created_by" value={form.created_by} onChange={change} required readOnly={Boolean(currentUser)} />
        </label>
      </div>

      <label>
        Explanation
        <textarea name="explanation" rows={2} value={form.explanation} onChange={change} />
      </label>

      <div className="qm-image-field">
        <div>
          <label>
            Question Image
            <input type="file" accept=".jpg,.jpeg,.png,.webp" onChange={chooseImage} />
          </label>
          <label>
            Or Image URL
            <input name="image_url" value={form.image_url} onChange={change} placeholder="https://..." />
          </label>
        </div>
        {(imagePreview || form.image_url) && (
          <div className="qm-image-preview">
            <img src={imagePreview || resolveImageUrl(form.image_url)} alt="Question preview" />
            <button type="button" className="qm-btn ghost" onClick={clearImage}>Remove image</button>
          </div>
        )}
      </div>

      <div className="qm-actions">
        <button className="qm-btn primary" type="submit" disabled={saving}>
          {saving ? "Saving..." : editing ? "Save Changes" : "Add Question"}
        </button>
        {editing && (
          <button type="button" className="qm-btn ghost" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
