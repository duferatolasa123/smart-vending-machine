const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

function formatApiError(detail) {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    return detail.map(item => {
      if (typeof item === "string") return item;
      const location = Array.isArray(item?.loc) ? item.loc.filter(part => part !== "body").join(".") : "";
      const message = item?.msg || item?.message || "Invalid request";
      return location ? `${location}: ${message}` : message;
    }).join("; ");
  }
  if (detail && typeof detail === "object") {
    return detail.message || detail.error || JSON.stringify(detail);
  }
  return "";
}

export async function apiRequest(path, options = {}) {
  const { token, headers: optionHeaders, ...requestOptions } = options;
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(optionHeaders || {}),
    },
    ...requestOptions,
  });
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) throw new Error(formatApiError(data?.detail) || `Request failed (${response.status})`);
  return data;
}
export { API_BASE_URL };
