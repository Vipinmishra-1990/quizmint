import React, { useEffect, useMemo, useState } from "react";
import "./App.css";
import Dashboard from "./components/Dashboard";
import DownloadHistory from "./components/DownloadHistory";
import ExcelUpload from "./components/ExcelUpload";
import LoginPanel from "./components/LoginPanel";
import { AuditLogs, MovementHistory } from "./components/LogTables";
import QuestionBank from "./components/QuestionBank";
import QuestionForm from "./components/QuestionForm";
import UploadReview from "./components/UploadReview";
import UserManagement from "./components/UserManagement";
import WorkflowQueue from "./components/WorkflowQueue";
import { getStoredSession, listUsers, logout } from "./api/questionApi";

const tabsByRole = {
  "Super Admin": [
    "Super Admin Dashboard",
    "User Management",
    "All Questions",
    "Draft Questions",
    "Submitted for Review",
    "Assigned for Review",
    "Under Review",
    "Approved Questions",
    "Submitted Questions",
    "Rejected Questions",
    "Duplicate Questions",
    "Movement History",
    "Audit Logs",
    "Excel Upload",
    "Upload Review",
    "Add Question",
    "Download History",
  ],
  "Content Manager": [
    "Content Manager Dashboard",
    "Draft Questions",
    "Submitted for Review",
    "Assigned for Review",
    "Workflow Tracking",
    "Excel Upload",
    "Upload Review",
    "Download History",
  ],
  Author: [
    "Author Dashboard",
    "My Drafts",
    "My Sent Back Questions",
    "My Created Questions",
    "Create Question",
    "Upload Excel",
  ],
  Reviewer: [
    "Reviewer Dashboard",
    "My Assigned Questions",
    "Under Review",
  ],
  "QA Lead": [
    "QA Lead Dashboard",
    "Approved Questions",
    "Submitted Questions",
    "Question Bank",
  ],
  Viewer: [
    "Viewer Dashboard",
    "Question Bank",
  ],
};

function roleOf(session) {
  return session?.user?.role_name || "Viewer";
}

function firstTab(session) {
  return tabsByRole[roleOf(session)]?.[0] || "Question Bank";
}

export default function App() {
  const [session, setSession] = useState(() => getStoredSession());
  const [activeTab, setActiveTab] = useState(() => firstTab(getStoredSession()));
  const [refreshKey, setRefreshKey] = useState(0);
  const [editing, setEditing] = useState(null);
  const [questionBankFilters, setQuestionBankFilters] = useState({});
  const [users, setUsers] = useState([]);

  const currentUser = session?.user;
  const role = roleOf(session);
  const tabs = useMemo(() => tabsByRole[role] || tabsByRole.Viewer, [role]);

  useEffect(() => {
    if (!session) return;
    if (role === "Super Admin" || role === "Content Manager") {
      listUsers().then(setUsers).catch(() => setUsers([]));
    }
  }, [session, role, refreshKey]);

  useEffect(() => {
    if (!tabs.includes(activeTab)) {
      setActiveTab(tabs[0]);
    }
  }, [tabs, activeTab]);

  function refreshAll() {
    setRefreshKey((value) => value + 1);
  }

  function handleEdit(question) {
    setEditing(question);
    setActiveTab(role === "Author" ? "Create Question" : "Add Question");
  }

  function handleSaved() {
    setEditing(null);
    refreshAll();
    setActiveTab(role === "Author" ? "My Drafts" : "Draft Questions");
  }

  function openQuestionBank(filters = {}) {
    setQuestionBankFilters(filters);
    setActiveTab("Question Bank");
  }

  function signOut() {
    logout();
    setSession(null);
    setUsers([]);
  }

  if (!session) {
    return <LoginPanel onLogin={(nextSession) => {
      setSession(nextSession);
      setActiveTab(firstTab(nextSession));
    }} />;
  }

  const queueProps = {
    currentUser,
    refreshKey,
    onChanged: refreshAll,
    onEdit: handleEdit,
    users,
  };

  function queue(title, filters) {
    return <WorkflowQueue title={title} filters={filters} {...queueProps} />;
  }

  function renderActiveTab() {
    if (activeTab.endsWith("Dashboard")) {
      return <Dashboard refreshKey={refreshKey} onOpenQuestionBank={openQuestionBank} currentUser={currentUser} />;
    }
    if (activeTab === "User Management") return <UserManagement refreshKey={refreshKey} />;
    if (activeTab === "All Questions") {
      return <QuestionBank refreshKey={refreshKey} onEdit={handleEdit} initialFilters={{}} currentUser={currentUser} />;
    }
    if (activeTab === "Question Bank") {
      return (
        <QuestionBank
          refreshKey={refreshKey}
          onEdit={handleEdit}
          initialFilters={role === "Viewer" ? { status: "Submitted" } : questionBankFilters}
          currentUser={currentUser}
        />
      );
    }
    if (activeTab === "Draft Questions") return queue("Draft Questions", { status: "Draft" });
    if (activeTab === "Submitted for Review") return queue("Submitted for Review", { status: "Submitted for Review" });
    if (activeTab === "Assigned for Review") return queue("Assigned for Review", { status: "Assigned for Review" });
    if (activeTab === "Under Review") return queue("Under Review", { status: "Under Review" });
    if (activeTab === "Approved Questions") return queue("Approved Questions", { status: "Approved" });
    if (activeTab === "Submitted Questions") return queue("Submitted Questions", { status: "Submitted" });
    if (activeTab === "Rejected Questions") return queue("Rejected Questions", { status: "Rejected" });
    if (activeTab === "Duplicate Questions") return queue("Duplicate Questions", { status: "Duplicate" });
    if (activeTab === "Workflow Tracking") {
      return <QuestionBank refreshKey={refreshKey} onEdit={handleEdit} initialFilters={{}} currentUser={currentUser} />;
    }
    if (activeTab === "My Drafts") return queue("My Drafts", { status: "Draft", created_by: currentUser.email });
    if (activeTab === "My Sent Back Questions") return queue("My Sent Back Questions", { status: "Sent Back", created_by: currentUser.email });
    if (activeTab === "My Created Questions") return queue("My Created Questions", { created_by: currentUser.email });
    if (activeTab === "My Assigned Questions") return queue("My Assigned Questions", { assigned_to: currentUser.email });
    if (activeTab === "Create Question" || activeTab === "Add Question") {
      return (
        <QuestionForm
          editing={editing}
          onSaved={handleSaved}
          onCancel={() => setEditing(null)}
          currentUser={currentUser}
        />
      );
    }
    if (activeTab === "Excel Upload" || activeTab === "Upload Excel") {
      return <ExcelUpload onUploaded={refreshAll} onSwitchTab={setActiveTab} currentUser={currentUser} />;
    }
    if (activeTab === "Upload Review") return <UploadReview refreshKey={refreshKey} onChanged={refreshAll} currentUser={currentUser} />;
    if (activeTab === "Movement History") return <MovementHistory refreshKey={refreshKey} />;
    if (activeTab === "Audit Logs") return <AuditLogs refreshKey={refreshKey} />;
    if (activeTab === "Download History") return <DownloadHistory refreshKey={refreshKey} />;
    return <QuestionBank refreshKey={refreshKey} onEdit={handleEdit} initialFilters={{}} currentUser={currentUser} />;
  }

  return (
    <div className="qm-app">
      <header className="qm-header">
        <div>
          <h1>QuizMint Question Repository</h1>
          <p>
            {role}: one question, one status, one owner. Draft to review, review to approval,
            QA final submit, then locked.
          </p>
        </div>
        <div className="qm-user-chip">
          <span>{currentUser.name}</span>
          <strong>{role}</strong>
          <button className="qm-btn light small" type="button" onClick={signOut}>Logout</button>
        </div>
      </header>

      <nav className="qm-tabs" aria-label="Question repository sections">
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

      <main className="qm-main">{renderActiveTab()}</main>
    </div>
  );
}
