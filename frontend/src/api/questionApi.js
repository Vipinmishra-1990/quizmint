import axios from "axios";

export const API_BASE = "http://localhost:8000";

const api = axios.create({
  baseURL: API_BASE,
  headers: { "Content-Type": "application/json" },
});

export const SESSION_KEY = "quizmint_user_session";

api.interceptors.request.use((config) => {
  const raw = localStorage.getItem(SESSION_KEY);
  if (raw) {
    try {
      const session = JSON.parse(raw);
      if (session?.access_token) {
        config.headers.Authorization = `Bearer ${session.access_token}`;
      }
    } catch {
      localStorage.removeItem(SESSION_KEY);
    }
  }
  return config;
});

function cleanParams(filters = {}) {
  const params = {};
  Object.entries(filters).forEach(([key, value]) => {
    if (Array.isArray(value) && value.length) {
      params[key] = value;
    } else if (value !== "" && value !== null && value !== undefined) {
      params[key] = value;
    }
  });
  return params;
}

function queryString(filters = {}) {
  const params = new URLSearchParams();
  Object.entries(cleanParams(filters)).forEach(([key, value]) => {
    if (Array.isArray(value)) {
      value.forEach((item) => params.append(key, item));
    } else {
      params.append(key, value);
    }
  });
  const value = params.toString();
  return value ? `?${value}` : "";
}

export function resolveImageUrl(imageUrl) {
  if (!imageUrl) return "";
  if (imageUrl.startsWith("http://") || imageUrl.startsWith("https://")) return imageUrl;
  return `${API_BASE}${imageUrl}`;
}

export async function listQuestions(filters = {}) {
  const res = await api.get("/questions", { params: cleanParams(filters) });
  return res.data;
}

export async function login(email, password) {
  const res = await api.post("/auth/login", { email, password });
  localStorage.setItem(SESSION_KEY, JSON.stringify(res.data));
  return res.data;
}

export function getStoredSession() {
  const raw = localStorage.getItem(SESSION_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    localStorage.removeItem(SESSION_KEY);
    return null;
  }
}

export function logout() {
  localStorage.removeItem(SESSION_KEY);
}

export async function listUsers() {
  const res = await api.get("/users");
  return res.data;
}

export async function createUser(payload) {
  const res = await api.post("/users/create", payload);
  return res.data;
}

export async function assignUserRole(user_id, role_name) {
  const res = await api.post("/users/assign-role", { user_id, role_name });
  return res.data;
}

export async function listRoles() {
  const res = await api.get("/users/roles");
  return res.data;
}

export async function getQuestions(filters = {}) {
  return listQuestions(filters);
}

export async function getQuestion(id) {
  const res = await api.get(`/questions/${id}`);
  return res.data;
}

export async function createQuestion(payload) {
  const res = await api.post("/questions/create", payload);
  return res.data;
}

export async function updateQuestion(id, payload) {
  const res = await api.put(`/questions/${id}`, payload);
  return res.data;
}

export async function deleteQuestion(id) {
  const res = await api.delete(`/questions/${id}`);
  return res.data;
}

export async function changeStatus(id, status, reviewed_by = "Vipin") {
  if (status === "Approved") {
    return approveQuestion(id, reviewed_by);
  }
  if (status === "Rejected") {
    return rejectQuestion(id, reviewed_by);
  }
  if (status === "Submitted") {
    return submitQuestion(id, reviewed_by);
  }

  const res = await api.patch(`/questions/${id}/status`, { status, reviewed_by });
  return res.data;
}

export async function approveQuestion(question_id, moved_by = "Vipin", comment = null) {
  const res = await api.post("/questions/review", { question_id, action: "Approved", comment });
  return res.data;
}

export async function rejectQuestion(question_id, moved_by = "Vipin", comment = null) {
  const res = await api.post("/questions/reject", { question_id, moved_by, comment });
  return res.data;
}

export async function submitQuestion(question_id, moved_by = "Vipin", comment = null) {
  const res = await api.post("/questions/final-submit", { question_id, comment });
  return res.data;
}

export async function sendBackQuestion(question_id, moved_by = "Vipin", comment = "Sent back") {
  const res = await api.post("/questions/send-back", { question_id, moved_by, comment });
  return res.data;
}

export async function submitForReview(question_id, comment = null) {
  const res = await api.post("/questions/submit-for-review", { question_id, comment });
  return res.data;
}

export async function assignReviewer(question_id, assigned_to, comment = null) {
  const res = await api.post("/questions/assign-reviewer", { question_id, assigned_to, comment });
  return res.data;
}

export async function startReview(question_id, comment = null) {
  const res = await api.post("/questions/start-review", { question_id, comment });
  return res.data;
}

export async function reviewQuestion(question_id, action, comment = null) {
  const res = await api.post("/questions/review", { question_id, action, comment });
  return res.data;
}

export async function finalSubmit(question_id, comment = null) {
  const res = await api.post("/questions/final-submit", { question_id, comment });
  return res.data;
}

export async function markDuplicate(question_id, comment = null) {
  const res = await api.post("/questions/mark-duplicate", { question_id, comment });
  return res.data;
}

export async function bulkStatus(question_ids, new_status, reviewed_by = "Vipin") {
  if (new_status === "Approved") {
    return bulkApprove(question_ids, reviewed_by);
  }
  if (new_status === "Submitted") {
    return bulkSubmit(question_ids, reviewed_by);
  }

  const res = await api.patch("/questions/bulk-status", {
    question_ids,
    new_status,
    reviewed_by,
  });
  return res.data;
}

export async function bulkApprove(question_ids, moved_by = "Vipin") {
  const res = await api.post("/questions/bulk-approve", { question_ids, moved_by });
  return res.data;
}

export async function bulkSubmit(question_ids, moved_by = "Vipin", comment = null) {
  const res = await api.post("/questions/bulk-submit", {
    question_ids,
    moved_by,
    comment,
  });
  return res.data;
}

export async function bulkAssign(question_ids, assigned_to, comment = null) {
  const res = await api.post("/questions/bulk-assign", { question_ids, assigned_to, comment });
  return res.data;
}

export async function bulkReject(question_ids, comment) {
  const res = await api.post("/questions/bulk-reject", { question_ids, comment });
  return res.data;
}

// Convenience: "Keep" moves Uploaded rows into Draft.
export async function keepUploaded(question_ids, reviewed_by = "Vipin") {
  return bulkStatus(question_ids, "Draft", reviewed_by);
}

export async function bulkDeleteQuestions(question_ids) {
  const res = await api.delete("/questions/bulk-delete", {
    data: { question_ids },
  });
  return res.data;
}

export async function uploadExcel(file) {
  const form = new FormData();
  form.append("file", file);
  const res = await api.post("/questions/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function uploadImage(file) {
  const form = new FormData();
  form.append("file", file);
  const res = await api.post("/questions/upload-image", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data;
}

export async function getDashboardSummary(filters = {}) {
  const res = await api.get("/questions/dashboard/summary", { params: cleanParams(filters) });
  return res.data;
}

export async function getPowerBIAnalytics() {
  const res = await api.get("/questions/powerbi/analytics");
  return res.data;
}

export async function listDownloads(limit = 200) {
  const res = await api.get("/questions/downloads", { params: { limit } });
  return res.data;
}

export async function listMovementLogs(limit = 500) {
  const res = await api.get("/movement-logs", { params: { limit } });
  return res.data;
}

export async function listAuditLogs(limit = 500) {
  const res = await api.get("/audit-logs", { params: { limit } });
  return res.data;
}

export async function getReviewerWorkload() {
  const res = await api.get("/dashboard/reviewer-workload");
  return res.data;
}

export function exportQuestionsExcel(filters = {}) {
  return `${API_BASE}/questions/export/excel${queryString(filters)}`;
}

export function exportQuestionsPDF(filters = {}) {
  return `${API_BASE}/questions/export/pdf${queryString(filters)}`;
}

export function exportExcelUrl(filters = {}) {
  return exportQuestionsExcel(filters);
}

export function exportPdfUrl(filters = {}) {
  return exportQuestionsPDF(filters);
}

export function excelTemplateUrl(questionTypes = []) {
  const params = new URLSearchParams();
  questionTypes.forEach((questionType) => {
    if (questionType) params.append("question_types", questionType);
  });
  const query = params.toString();
  return `${API_BASE}/questions/template/excel${query ? `?${query}` : ""}`;
}

export default api;
