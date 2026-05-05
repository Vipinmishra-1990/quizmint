import React, { useState } from "react";
import "./App.css";
import Dashboard from "./components/Dashboard";
import DraftQuestions from "./components/DraftQuestions";
import DownloadHistory from "./components/DownloadHistory";
import ExcelUpload from "./components/ExcelUpload";
import QuestionForm from "./components/QuestionForm";
import SubmittedQuestions from "./components/SubmittedQuestions";
import ApprovedQuestions from "./components/ApprovedQuestions";
import RejectedQuestions from "./components/RejectedQuestions";
import QuestionBank from "./components/QuestionBank";
import PowerBIAnalytics from "./components/PowerBIAnalytics";
import UploadReview from "./components/UploadReview";

const tabs = [
  "Operational Dashboard",
  "Power BI Analytics",
  "Question Bank",
  "Add Question",
  "Excel Upload",
  "Upload Review",
  "Draft Questions",
  "Approved Questions",
  "Submitted Questions",
  "Rejected Questions",
  "Download History",
];

export default function App() {
  const [activeTab, setActiveTab] = useState("Operational Dashboard");
  const [refreshKey, setRefreshKey] = useState(0);
  const [editing, setEditing] = useState(null);
  const [questionBankFilters, setQuestionBankFilters] = useState({});

  function refreshAll() {
    setRefreshKey((value) => value + 1);
  }

  function handleEdit(question) {
    setEditing(question);
    setActiveTab("Add Question");
  }

  function handleSaved() {
    setEditing(null);
    refreshAll();
    setActiveTab("Draft Questions");
  }

  function openQuestionBank(filters = {}) {
    setQuestionBankFilters(filters);
    setActiveTab("Question Bank");
  }

  function handleUploaded() {
    refreshAll();
  }

  return (
    <div className="qm-app">
      <header className="qm-header">
        <div>
          <h1>QuizMint Question Bank Engine</h1>
          <p>
            Workflow: Upload → Review → Draft → Approve → Submit (final). Track every export,
            with delete protection on Approved and Submitted rows.
          </p>
        </div>
      </header>

      <nav className="qm-tabs" aria-label="Question bank sections">
        {tabs.map((tab) => (
          <button
            key={tab}
            type="button"
            className={activeTab === tab ? "qm-tab active" : "qm-tab"}
            onClick={() => setActiveTab(tab)}
          >
            {tab}
          </button>
        ))}
      </nav>

      <main className="qm-main">
        {activeTab === "Operational Dashboard" && (
          <Dashboard refreshKey={refreshKey} onOpenQuestionBank={openQuestionBank} />
        )}
        {activeTab === "Power BI Analytics" && <PowerBIAnalytics refreshKey={refreshKey} />}
        {activeTab === "Add Question" && (
          <QuestionForm
            editing={editing}
            onSaved={handleSaved}
            onCancel={() => setEditing(null)}
          />
        )}
        {activeTab === "Question Bank" && (
          <QuestionBank
            refreshKey={refreshKey}
            onEdit={handleEdit}
            initialFilters={questionBankFilters}
          />
        )}
        {activeTab === "Excel Upload" && (
          <ExcelUpload onUploaded={handleUploaded} onSwitchTab={setActiveTab} />
        )}
        {activeTab === "Upload Review" && (
          <UploadReview refreshKey={refreshKey} onChanged={refreshAll} />
        )}
        {activeTab === "Draft Questions" && (
          <DraftQuestions refreshKey={refreshKey} onChanged={refreshAll} onEdit={handleEdit} />
        )}
        {activeTab === "Approved Questions" && (
          <ApprovedQuestions refreshKey={refreshKey} onChanged={refreshAll} />
        )}
        {activeTab === "Submitted Questions" && (
          <SubmittedQuestions refreshKey={refreshKey} onChanged={refreshAll} />
        )}
        {activeTab === "Rejected Questions" && (
          <RejectedQuestions refreshKey={refreshKey} onChanged={refreshAll} onEdit={handleEdit} />
        )}
        {activeTab === "Download History" && <DownloadHistory refreshKey={refreshKey} />}
      </main>
    </div>
  );
}
