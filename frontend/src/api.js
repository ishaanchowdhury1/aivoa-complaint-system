// api.js - all calls to the FastAPI backend live here in one place
import axios from "axios";

const BASE = "http://localhost:8000";

export const processText = (text, current_form) =>
  axios.post(`${BASE}/api/process`, { text, current_form }).then((r) => r.data);

export const uploadFile = (file) => {
  const fd = new FormData();
  fd.append("file", file);
  return axios.post(`${BASE}/api/upload`, fd).then((r) => r.data);
};

export const commitComplaint = (form_data, risk) =>
  axios.post(`${BASE}/api/commit`, { form_data, risk }).then((r) => r.data);
