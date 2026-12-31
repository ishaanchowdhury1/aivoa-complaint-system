// api.js - all calls to the FastAPI backend live here in one place
import axios from "axios";

export const DEFAULT_API_URL = "http://localhost:8000";

export const resolveApiUrl = (value) => value || DEFAULT_API_URL;

export const API_BASE_URL = resolveApiUrl(import.meta.env?.VITE_API_URL);

export const getHealth = () =>
  axios.get(`${API_BASE_URL}/`).then((r) => r.data);

export const processText = (text, current_form) =>
  axios.post(`${API_BASE_URL}/api/process`, { text, current_form }).then((r) => r.data);

export const uploadFile = (file) => {
  const fd = new FormData();
  fd.append("file", file);
  return axios.post(`${API_BASE_URL}/api/upload`, fd).then((r) => r.data);
};

export const commitComplaint = (form_data, risk) =>
  axios.post(`${API_BASE_URL}/api/commit`, { form_data, risk }).then((r) => r.data);
