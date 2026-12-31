// App.jsx - the whole two-panel screen.
// LEFT panel  = the "Log Customer Complaint" form (reads from Redux).
// RIGHT panel = the "AIVOA Copilot" chat (sends text/files to the backend).
import { useEffect, useState } from "react";
import { useSelector, useDispatch } from "react-redux";
import { setForm, setRisk, addMessage } from "./complaintSlice";
import {
  API_BASE_URL,
  getHealth,
  processText,
  uploadFile,
  commitComplaint,
} from "./api";

// turn an axios error into a message a person can act on
const errorText = (e) =>
  e.response?.data?.detail ||
  (e.code === "ERR_NETWORK"
    ? `Cannot reach the backend at ${API_BASE_URL}. Is it running?`
    : e.message);

// which fields sit side-by-side, and their labels
const rows = [
  [["complaint_source", "Complaint Source"], ["customer_name", "Customer Name"]],
  [["product_name", "Product Name"], ["product_strength", "Product Strength/Grade"]],
  [["batch_number", "Batch / Lot Number"], ["affected_quantity", "Affected Quantity"]],
  [["manufacturing_date", "Manufacturing Date"], ["expiry_date", "Expiry Date"]],
];

export default function App() {
  const dispatch = useDispatch();
  const { form, risk, status, messages } = useSelector((s) => s.complaint);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState(null);

  useEffect(() => {
    let active = true;
    getHealth()
      .then((data) => {
        if (active && data?.mode) setMode(data.mode);
      })
      .catch(() => {
        // Ignore startup health check failures; errors surface on submit.
      });
    return () => {
      active = false;
    };
  }, []);

  // one handler for both text and file results
  const handleResult = (data) => {
    if (data?.mode) setMode(data.mode);
    dispatch(setForm(data.form_data));
    dispatch(setRisk(data.risk));
    dispatch(addMessage({ role: "assistant", text: data.reply }));
  };

  const send = async () => {
    if (!input.trim()) return;
    const text = input;
    dispatch(addMessage({ role: "user", text }));
    setInput("");
    setLoading(true);
    try {
      handleResult(await processText(text, form));
    } catch (e) {
      dispatch(addMessage({ role: "assistant", text: errorText(e) }));
    }
    setLoading(false);
  };

  const onUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    dispatch(addMessage({ role: "user", text: `Uploaded: ${file.name}` }));
    setLoading(true);
    try {
      handleResult(await uploadFile(file));
    } catch (err) {
      dispatch(addMessage({ role: "assistant", text: errorText(err) }));
    }
    setLoading(false);
    e.target.value = ""; // allow re-uploading the same file
  };

  const commit = async () => {
    try {
      const res = await commitComplaint(form, risk || {});
      dispatch(addMessage({ role: "assistant", text: `Committed to QMS Ledger. Record ID: ${res.id}.` }));
    } catch (e) {
      dispatch(addMessage({ role: "assistant", text: "Commit failed: " + errorText(e) }));
    }
  };

  const edit = (key, value) => dispatch(setForm({ [key]: value }));

  return (
    <div className="shell">
      {mode === "demo" && (
        <div className="demo-banner" role="status">
          Scripted demo, no AI model is used. Add GROQ_API_KEY for live mode.
        </div>
      )}
      <div className={`app${mode === "demo" ? " with-banner" : ""}`}>
        {/* ---------------- LEFT: form ---------------- */}
        <div className="panel">
          <div className="header-row">
            <div>
              <h1>Log Customer Complaint</h1>
              <p className="subtitle">API &amp; FDF Quality Assurance Module</p>
            </div>
            <span className={`badge ${status === "Ready to Commit" ? "green" : "yellow"}`}>
              {status}
            </span>
          </div>

          <h3 className="section">1. Origin &amp; Customer Details</h3>
          <FieldRow row={rows[0]} form={form} edit={edit} />

          <h3 className="section">2. Product &amp; Batch Identification</h3>
          {rows.slice(1).map((r, i) => <FieldRow key={i} row={r} form={form} edit={edit} />)}

          <h3 className="section">3. Defect Analysis</h3>
          <Field label="Complaint Category" value={form.complaint_category}
                 onChange={(v) => edit("complaint_category", v)} />
          <div className="field">
            <label>Complaint Description</label>
            <textarea value={form.complaint_description}
                      onChange={(e) => edit("complaint_description", e.target.value)} />
          </div>

          {risk && (
            <div className="risk-box">
              <h4>🛡 AI Copilot Risk Assessment</h4>
              {risk.duplicate_warning && (
                <div className="duplicate-warning">
                  {risk.duplicate_warning}
                </div>
              )}
              {risk.status === "unavailable" ? (
                <div className="risk-unavailable">
                  <strong>Risk assessment unavailable, assess manually</strong>
                  {risk.reason && <p className="risk-reason">{risk.reason}</p>}
                </div>
              ) : (
                <>
                  <div className="grid2">
                    <Field label="Severity (Suggested)" value={risk.severity} readOnly />
                    <Field label="Suggested Next Action" value={risk.suggested_next_action} readOnly />
                  </div>
                  <Field label="Initial Risk Assessment" value={risk.initial_risk_assessment} readOnly />
                  <Field label="Root Cause Recommendation" value={risk.root_cause_recommendation} readOnly />
                  <Field label="CAPA Recommendation" value={risk.capa_recommendation} readOnly />
                </>
              )}
            </div>
          )}

          <button className="commit-btn" onClick={commit}>Commit to QMS Ledger</button>
        </div>

        {/* ---------------- RIGHT: copilot ---------------- */}
        <div className="panel">
          <h2>🧪 AIVOA Copilot</h2>
          <p className="subtitle">Drop complaint files or paste text below.</p>

          <div className="messages">
            {messages.map((m, i) => (
              <div key={i} className={`msg ${m.role}`}>{m.text}</div>
            ))}
            {loading && <div className="msg assistant">Processing…</div>}
          </div>

          <div className="input-row">
            <label className="clip">📎
              <input type="file" hidden accept=".pdf,.txt" onChange={onUpload} />
            </label>
            <input type="text" value={input}
                   placeholder="Type a message or paste a complaint..."
                   onChange={(e) => setInput(e.target.value)}
                   onKeyDown={(e) => e.key === "Enter" && send()} />
            <button onClick={send}>✔</button>
          </div>
        </div>
      </div>
    </div>
  );
}

function FieldRow({ row, form, edit }) {
  return (
    <div className="grid2">
      {row.map(([key, label]) => (
        <Field key={key} label={label} value={form[key]}
               onChange={(v) => edit(key, v)} />
      ))}
    </div>
  );
}

function Field({ label, value, onChange, readOnly }) {
  return (
    <div className="field">
      <label>{label}</label>
      <input value={value || ""} readOnly={readOnly}
             onChange={(e) => onChange && onChange(e.target.value)} />
    </div>
  );
}
