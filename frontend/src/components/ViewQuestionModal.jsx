import React from "react";
import { resolveImageUrl } from "../api/questionApi";

export default function ViewQuestionModal({ question, onClose }) {
  const options = [
    ["A", question.option_a],
    ["B", question.option_b],
    ["C", question.option_c],
    ["D", question.option_d],
    ["E", question.option_e],
  ].filter(([, value]) => value);

  return (
    <div className="qm-modal-backdrop" role="dialog" aria-modal="true">
      <div className="qm-modal">
        <div className="qm-modal-header">
          <div>
            <h2>Question #{question.id}</h2>
            <span>{question.question_type} - {question.status}</span>
          </div>
          <button className="qm-icon-btn" type="button" onClick={onClose} aria-label="Close">x</button>
        </div>

        {question.image_url && (
          <img className="qm-full-image" src={resolveImageUrl(question.image_url)} alt="Question" />
        )}

        {question.case_text && (
          <section className="qm-modal-block">
            <h3>Case Text</h3>
            <p>{question.case_text}</p>
          </section>
        )}

        <section className="qm-modal-block">
          <h3>Question</h3>
          <p>{question.question_text}</p>
        </section>

        {options.length > 0 && (
          <section className="qm-modal-block">
            <h3>Options</h3>
            <div className="qm-options">
              {options.map(([letter, value]) => (
                <div key={letter}><strong>{letter}.</strong> {value}</div>
              ))}
            </div>
          </section>
        )}

        <section className="qm-modal-block">
          <h3>Answer</h3>
          <p>{question.correct_answers || question.correct_answer || "-"}</p>
        </section>

        {question.explanation && (
          <section className="qm-modal-block">
            <h3>Explanation</h3>
            <p>{question.explanation}</p>
          </section>
        )}
      </div>
    </div>
  );
}
