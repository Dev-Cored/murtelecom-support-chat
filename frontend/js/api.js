// локально фронт открыт через Live Server на 5500, а бэк на 8000;
// в Docker nginx отдаёт фронт и проксирует API по адресу /api
export const API_URL = location.port === "5500" ? "http://127.0.0.1:8000" : "/api";

const TOKEN_KEY = "murtelecom_token";
const SESSION_KEY = "murtelecom_session_id";

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

export const storage = {
  getToken: () => localStorage.getItem(TOKEN_KEY),
  setToken: (token) => localStorage.setItem(TOKEN_KEY, token),
  getSessionId: () => Number(localStorage.getItem(SESSION_KEY)) || null,
  setSessionId: (id) => localStorage.setItem(SESSION_KEY, String(id)),
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(SESSION_KEY);
  },
};

// FastAPI отдаёт ошибку либо строкой, либо списком ошибок Pydantic
function readErrorDetail(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail[0].msg.replace(/^Value error, /, "");
  }
  return "Что-то пошло не так";
}

async function request(path, { method = "GET", body } = {}) {
  const headers = { "Content-Type": "application/json" };
  const token = storage.getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "Не получается достучаться до сервера. Он запущен?");
  }

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(response.status, readErrorDetail(data?.detail));
  }
  return data;
}

export const register = (username, password) =>
  request("/auth/register", { method: "POST", body: { username, password } });

export async function login(username, password) {
  const data = await request("/auth/login", { method: "POST", body: { username, password } });
  storage.setToken(data.access_token);
  return data;
}

export const getMe = () => request("/auth/me");

export async function createSession() {
  const session = await request("/chat/session", { method: "POST" });
  storage.setSessionId(session.id);
  return session;
}

export const sendMessage = (sessionId, text) =>
  request("/chat/message", { method: "POST", body: { session_id: sessionId, text } });

export const getHistory = (sessionId) => request(`/chat/history/${sessionId}`);
