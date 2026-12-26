import { API } from "./api.js";

// Only anonymous, read-only health probes are retried. No idle keep-alive.
function delay(ms, signal) {
  return new Promise(resolve => {
    if (signal?.aborted) return resolve();
    const finish = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", finish);
      resolve();
    };
    const timer = setTimeout(finish, ms);
    signal?.addEventListener("abort", finish, {once: true});
  });
}

export async function waitForBackend({
  signal, fetchImpl = globalThis.fetch, timeoutMs = 90000,
  attemptMs = 20000, intervalMs = 3000,
} = {}) {
  const deadline = performance.now() + timeoutMs;
  while (!signal?.aborted && performance.now() < deadline) {
    const attempt = new AbortController();
    const cancel = () => attempt.abort();
    signal?.addEventListener("abort", cancel, {once: true});
    const timer = setTimeout(cancel, Math.min(attemptMs, deadline - performance.now()));
    try {
      const response = await fetchImpl(API + "/api/health", {
        method: "GET", cache: "no-store", credentials: "omit", signal: attempt.signal,
      });
      if (response.ok) {
        const body = await response.json();
        if (!attempt.signal.aborted && !signal?.aborted &&
            body?.status === "ok" && body?.database === "connected") return true;
      }
    } catch {
      // An offline browser, gateway error, timeout or startup HTML is not readiness.
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener("abort", cancel);
    }
    if (signal?.aborted) break;
    await delay(Math.min(intervalMs, Math.max(0, deadline - performance.now())), signal);
  }
  return false;
}
