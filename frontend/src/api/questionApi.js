import axios from "axios";

export const API_BASE = "http://localhost:8000";

const api = axios.create({
  baseURL: API_BASE,
  headers: { "Content-Type": "application/json" },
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

export async function getQuestions(filters = {}) {
  return listQuestions(filters);
}

export async function getQuestion(id) {
  const res = await api.get(`/questions/${id}`);
  return res.data;
}

export async function createQuestion(payload) {
  const res = await api.post("/questions", payload);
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
  const res = await api.patch(`/questions/${id}/status`, { status, reviewed_by });
  return res.data;
}

export async function bulkStatus(question_ids, new_status, reviewed_by = "Vipin") {
  const res = await api.patch("/questions/bulk-status", {
    question_ids,
    new_status,
    reviewed_by,
  });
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
  const res = await api.post("/questions/upload-excel", form, {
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
