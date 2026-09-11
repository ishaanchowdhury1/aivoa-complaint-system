// store.js - the single global Redux store for the whole app
import { configureStore } from "@reduxjs/toolkit";
import complaintReducer from "./complaintSlice";

export const store = configureStore({
  reducer: { complaint: complaintReducer },
});
