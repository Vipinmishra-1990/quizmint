import React, { useEffect, useState } from "react";
import { assignUserRole, createUser, listRoles, listUsers } from "../api/questionApi";

const emptyUser = {
  name: "",
  email: "",
  password: "QuizMint@123",
  role_name: "Viewer",
  is_active: true,
};

export default function UserManagement({ refreshKey }) {
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [form, setForm] = useState(emptyUser);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  function load() {
    setError("");
    Promise.all([listUsers(), listRoles()])
      .then(([userRows, roleRows]) => {
        setUsers(userRows);
        setRoles(roleRows);
      })
      .catch((err) => setError(err?.response?.data?.detail || err.message));
  }

  useEffect(() => {
    load();
  }, [refreshKey]);

  function change(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  async function submit(event) {
    event.preventDefault();
    setMessage("");
    setError("");
    try {
      await createUser(form);
      setForm(emptyUser);
      setMessage("User created.");
      load();
    } catch (err) {
      setError(err?.response?.data?.detail || err.message);
    }
  }

  async function changeRole(userId, roleName) {
    setMessage("");
    setError("");
    try {
      await assignUserRole(userId, roleName);
      setMessage("Role updated.");
      load();
    } catch (err) {
      setError(err?.response?.data?.detail || err.message);
    }
  }

  return (
    <div className="qm-stack">
      <section className="qm-panel qm-filter-panel">
        <div className="qm-section-title">
          <h2>User Management</h2>
          <span>Create users and assign workflow roles.</span>
        </div>
        {error && <div className="qm-alert error">{error}</div>}
        {message && <div className="qm-alert info">{message}</div>}
        <form className="qm-form-grid" onSubmit={submit}>
          <label>Name<input name="name" value={form.name} onChange={change} required /></label>
          <label>Email<input name="email" type="email" value={form.email} onChange={change} required /></label>
          <label>Password<input name="password" type="password" value={form.password} onChange={change} required /></label>
          <label>
            Role
            <select name="role_name" value={form.role_name} onChange={change}>
              {roles.map((role) => <option key={role.id}>{role.name}</option>)}
            </select>
          </label>
          <div className="qm-form-action-cell">
            <button className="qm-btn primary" type="submit">Create User</button>
          </div>
        </form>
      </section>

      <section className="qm-panel">
        <div className="qm-section-title">
          <h2>Users</h2>
          <span>{users.length} active/inactive account{users.length === 1 ? "" : "s"}</span>
        </div>
        <div className="qm-table-wrap">
          <table className="qm-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Role</th>
                <th>Active</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id}>
                  <td>{user.name}</td>
                  <td>{user.email}</td>
                  <td>
                    <select value={user.role_name || ""} onChange={(event) => changeRole(user.id, event.target.value)}>
                      {roles.map((role) => <option key={role.id}>{role.name}</option>)}
                    </select>
                  </td>
                  <td>{user.is_active ? "Yes" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
