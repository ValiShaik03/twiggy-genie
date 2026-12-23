const API = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export async function api(path, method = "GET", data, token) {
  const response = await fetch(API + path, {
    method,
    headers: {
      ...(data !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    ...(data !== undefined ? { body: JSON.stringify(data) } : {}),
  });
  const result = await response.json();
  if (!response.ok) {
    const detail = result.detail;
    throw new Error(typeof detail === "string" ? detail :
      Array.isArray(detail) ? detail.map(e => e.msg).join("; ") : "Request failed");
  }
  return result;
}
