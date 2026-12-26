export const API = (import.meta.env?.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function api(path, method = "GET", data, token) {
  let response;
  try {
    response = await fetch(API + path, {
      method,
      cache: "no-store",
      headers: {
        ...(data !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      ...(data !== undefined ? { body: JSON.stringify(data) } : {}),
    });
  } catch {
    throw new ApiError(0, "Could not reach Twiggy Genie. Check your connection.");
  }
  let result;
  try { result = await response.json(); } catch { result = null; }
  if (!response.ok) {
    const detail = result?.detail;
    const fallback = {401:"Session expired or credentials invalid.",404:"Resource not found.",409:"Request conflicts with current state.",422:"Check the submitted values.",429:"Too many requests. Wait before trying again."};
    const message = typeof detail === "string" ? detail :
      Array.isArray(detail) ? detail.map(e => e.msg).join("; ") :
      Array.isArray(detail?.violations) ? [detail.message, ...detail.violations].filter(Boolean).join(": ") :
      fallback[response.status] || "The server could not complete the request.";
    throw new ApiError(response.status, response.status >= 500 ? "The server could not complete the request." : message);
  }
  if (result === null) throw new ApiError(0, "No valid response was received.");
  return result;
}
