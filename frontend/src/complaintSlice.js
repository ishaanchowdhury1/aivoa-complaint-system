// complaintSlice.js
// Redux Toolkit slice = one piece of global state + the functions that change it.
// This holds the whole complaint (form fields, risk box, status badge, chat messages).
import { createSlice } from "@reduxjs/toolkit";

const emptyForm = {
  complaint_source: "",
  customer_name: "",
  product_name: "",
  product_strength: "",
  batch_number: "",
  affected_quantity: "",
  manufacturing_date: "",
  expiry_date: "",
  complaint_category: "",
  complaint_description: "",
};

const complaintSlice = createSlice({
  name: "complaint",
  initialState: {
    form: emptyForm,
    risk: null,
    status: "Pending Triage",
    messages: [
      {
        role: "assistant",
        text: "Ready to process new complaints. Paste the raw email or upload a PDF of the complaint report. I will extract the data and run the initial risk assessment.",
      },
    ],
  },
  reducers: {
    // merge new AI-extracted fields into the form and flip the badge
    setForm: (state, action) => {
      state.form = { ...state.form, ...action.payload };
      state.status = "Ready to Commit";
    },
    setRisk: (state, action) => {
      if (action.payload) state.risk = action.payload; // ignore null (correction path)
    },
    addMessage: (state, action) => {
      state.messages.push(action.payload);
    },
    resetComplaint: (state) => {
      state.form = emptyForm;
      state.risk = null;
      state.status = "Pending Triage";
    },
  },
});

export const { setForm, setRisk, addMessage, resetComplaint } = complaintSlice.actions;
export default complaintSlice.reducer;
