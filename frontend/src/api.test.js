import test from "node:test";
import assert from "node:assert/strict";

import { API_BASE_URL, DEFAULT_API_URL, resolveApiUrl } from "./api.js";

test("API_BASE_URL defaults to http://localhost:8000 when VITE_API_URL is unset", () => {
  assert.equal(DEFAULT_API_URL, "http://localhost:8000");
  assert.equal(API_BASE_URL, "http://localhost:8000");
});

test("resolveApiUrl uses provided VITE_API_URL and falls back for empty values", () => {
  assert.equal(resolveApiUrl("https://api.example.com"), "https://api.example.com");
  assert.equal(resolveApiUrl(""), "http://localhost:8000");
  assert.equal(resolveApiUrl(undefined), "http://localhost:8000");
});
