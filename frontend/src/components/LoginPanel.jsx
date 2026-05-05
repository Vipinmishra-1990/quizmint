import React, { useState } from "react";
import { login } from "../api/questionApi";

const demoUsers = [
  ["Super Admin", "admin@quizmint.local", "Admin@123"],
  ["Content Manager", "manager@quizmint.local", "QuizMint@123"],
  ["Author", "author@quizmint.local", "QuizMint@123"],
  ["Reviewer", "reviewer@quizmint.local", "QuizMint@123"],
  ["QA Lead", "qa@quizmint.local", "QuizMint@123"],
  ["Viewer", "viewer@quizmint.local", "QuizMint@123"],
];

export default function LoginPanel({ onLogin }) {
  const [email, setEmail] = useState("admin@quizmint.local");
  const [password, setPassword] = useState("Admin@123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const session = await login(email, password);
      onLogin(session);
    } catch (err) {
      setError(err?.response?.data?.detail || err.message);
    } finally {
      setLoading(false);
    }
  }

  function pick(user) {
    setEmail(user[1]);
    setPassword(user[2]);
  }

  return (
    <main className="qm-login-shell">
      <form className="qm-panel qm-login-panel" onSubmit={submit}>
        <div className="qm-section-title">
          <h2>QuizMint Login</h2>
          <span>Role-based question workflow</span>
        </div>
        {error && <div className="qm-alert error">{error}</div>}
        <label>
          Email
          <input value={email} onChange={(event) => setEmail(event.target.value)} />
        </label>
        <label>
          Password
          <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
        </label>
        <button className="qm-btn primary" type="submit" disabled={loading}>
          {loading ? "Signing in..." : "Login"}
        </button>
        <div className="qm-demo-logins">
          {demoUsers.map((user) => (
            <button key={user[0]} type="button" className="qm-btn ghost small" onClick={() => pick(user)}>
              {user[0]}
            </button>
          ))}
        </div>
      </form>
    </main>
  );
}
