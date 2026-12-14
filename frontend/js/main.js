import * as api from "./api.js";
import { storage } from "./api.js";
import * as chat from "./chat.js";
import { HANG_DELAY, fakeHang, initEasterEggs, runEffect } from "./easter-eggs.js";
import { isSoundOn, playMood, setSoundOn } from "./sounds.js";
import {
  MAX_MESSAGE_LENGTH,
  showFieldError,
  validateMessage,
  validatePassword,
  validateUsername,
} from "./validation.js";

const authForm = document.getElementById("auth-form");
const authTitle = document.getElementById("auth-title");
const authHint = document.getElementById("auth-hint");
const authError = document.getElementById("auth-error");
const authSubmit = document.getElementById("auth-submit");
const authSwitch = document.getElementById("auth-switch");
const authSwitchText = document.getElementById("auth-switch-text");
const usernameInput = document.getElementById("username");
const passwordInput = document.getElementById("password");
const usernameError = document.getElementById("username-error");
const passwordError = document.getElementById("password-error");

const chatBody = document.getElementById("chat-body");
const chatTools = document.getElementById("chat-tools");
const chatStatus = document.getElementById("chat-status");
const chatForm = document.getElementById("chat-form");
const messageInput = document.getElementById("message-input");
const messageError = document.getElementById("message-error");
const messageCount = document.getElementById("message-count");
const clearButton = document.getElementById("clear-btn");
const logoutButton = document.getElementById("logout-btn");
const soundButton = document.getElementById("sound-btn");

const DEFAULT_STATUS = "онлайн, немножко сонный";
let mode = "login";
let busy = false;
let currentUser = "";

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const typingDelay = () => 800 + Math.random() * 700;

/* ---------- экраны ---------- */

function showAuth(message = "") {
  chatBody.hidden = true;
  chatTools.hidden = true;
  authForm.hidden = false;
  chatStatus.textContent = DEFAULT_STATUS;
  authError.textContent = message;
}

// в статусе чата видно, кто сейчас отвечает: нейросеть или обычный бот
function showSource(source) {
  const who = source === "llm" ? "думает нейросетью" : "отвечает по шпаргалке";
  chatStatus.textContent = `онлайн, ${who}, болтает с ${currentUser}`;
}

function showChat(username) {
  authForm.hidden = true;
  chatBody.hidden = false;
  chatTools.hidden = false;
  currentUser = username;
  chatStatus.textContent = `онлайн, болтает с ${username}`;
  messageInput.focus();
}

function logout(message = "") {
  storage.clear();
  chat.clearMessages();
  authForm.reset();
  showAuth(message);
}

/* ---------- вход и регистрация ---------- */

function setMode(newMode) {
  mode = newMode;
  const isLogin = mode === "login";
  authTitle.textContent = isLogin ? "Вход в чат" : "Регистрация";
  authHint.textContent = isLogin
    ? "Мурзя отвечает только своим. Войди, и можно болтать~"
    : "Заведи аккаунт, и Мурзя запомнит все ваши разговоры :3";
  authSubmit.textContent = isLogin ? "Войти" : "Зарегистрироваться";
  authSwitchText.textContent = isLogin ? "Ещё нет аккаунта?" : "Уже есть аккаунт?";
  authSwitch.textContent = isLogin ? "Зарегистрироваться" : "Войти";
  passwordInput.autocomplete = isLogin ? "current-password" : "new-password";
  authError.textContent = "";
}

function validateAuthForm() {
  const usernameMessage = validateUsername(usernameInput.value);
  const passwordMessage = validatePassword(passwordInput.value);
  showFieldError(usernameInput, usernameError, usernameMessage);
  showFieldError(passwordInput, passwordError, passwordMessage);
  return !usernameMessage && !passwordMessage;
}

async function handleAuthSubmit(event) {
  event.preventDefault();
  authError.textContent = "";
  if (!validateAuthForm()) return;

  const username = usernameInput.value.trim();
  const password = passwordInput.value;
  authSubmit.disabled = true;
  try {
    if (mode === "register") await api.register(username, password);
    await api.login(username, password);
    authForm.reset();
    showChat(username);
    await openSession();
  } catch (error) {
    if (authForm.hidden) chat.addNotice(error.message);
    else authError.textContent = error.message;
  } finally {
    authSubmit.disabled = false;
  }
}

/* ---------- сессия и история ---------- */

async function startNewSession() {
  chat.clearMessages();
  await api.createSession();
  chat.addMessage({ sender: "bot", text: chat.GREETING });
}

async function openSession() {
  const sessionId = storage.getSessionId();
  if (sessionId) {
    try {
      const history = await api.getHistory(sessionId);
      chat.clearMessages();
      chat.addMessage({ sender: "bot", text: chat.GREETING });
      history.messages.forEach(chat.addMessage);
      return;
    } catch (error) {
      if (error.status === 401 || error.status === 0) throw error;
      // 403 или 404: сессия чужая или удалена, начинаем новую
    }
  }
  await startNewSession();
}

/* ---------- звук ---------- */

function showSoundState() {
  const on = isSoundOn();
  soundButton.textContent = on ? "Звук: вкл" : "Звук: выкл";
  soundButton.setAttribute("aria-pressed", String(on));
}

soundButton.addEventListener("click", () => {
  setSoundOn(!isSoundOn());
  showSoundState();
});
showSoundState();

/* ---------- отправка сообщений ---------- */

function updateCounter() {
  const length = messageInput.value.trim().length;
  messageCount.textContent = `${length} / ${MAX_MESSAGE_LENGTH}`;
  messageCount.classList.toggle("is-over", length > MAX_MESSAGE_LENGTH);
}

function autoGrow() {
  messageInput.style.height = "auto";
  const borders = messageInput.offsetHeight - messageInput.clientHeight;
  const height = messageInput.scrollHeight + borders;
  messageInput.style.height = `${height}px`;
  // полоса прокрутки нужна, только когда текст упёрся в max-height из CSS
  messageInput.style.overflowY = height > messageInput.offsetHeight ? "auto" : "hidden";
}

function showMessageError(message) {
  messageError.textContent = message;
  messageInput.classList.toggle("is-invalid", Boolean(message));
}

async function handleSend(event) {
  event.preventDefault();
  if (busy) return;

  const text = messageInput.value.trim();
  const problem = validateMessage(text);
  showMessageError(problem);
  if (problem) return;

  chat.addMessage({ sender: "user", text });
  messageInput.value = "";
  updateCounter();
  autoGrow();

  busy = true;
  chat.setBusy(true);
  chat.showTyping(true);
  try {
    const [reply] = await Promise.all([
      api.sendMessage(storage.getSessionId(), text),
      wait(typingDelay()),
    ]);
    chat.showTyping(false);
    chat.addMessage(reply.bot_message);
    playMood(reply.mood);
    showSource(reply.source);
    if (reply.effect && reply.effect !== "hang") runEffect(reply.effect);
    if (reply.effect === "hang") {
      await wait(HANG_DELAY / 2);
      chat.addNotice("Мурзя медленно тянет лапку к твоему кабелю…");
      await wait(HANG_DELAY / 2);
      await fakeHang();
      if (reply.followup_message) {
        chat.addMessage(reply.followup_message);
        playMood("calm"); // простил и успокоился
      }
    }
  } catch (error) {
    chat.showTyping(false);
    await handleChatError(error, text);
  } finally {
    busy = false;
    chat.setBusy(false);
  }
}

// unsentText: текст, который не удалось отправить, возвращаем его в поле ввода
async function handleChatError(error, unsentText = "") {
  if (error.status === 401) {
    logout("Время входа истекло. Войди ещё раз, пожалуйста~");
    return;
  }
  if (error.status === 403 || error.status === 404) {
    await startNewSession();
    chat.addNotice("Старая сессия потерялась, я начал новую. Отправь вопрос ещё раз~");
  } else {
    chat.addNotice(error.message);
  }
  if (unsentText) {
    messageInput.value = unsentText;
    updateCounter();
    autoGrow();
  }
}

async function handleClear() {
  if (busy) return;
  busy = true;
  clearButton.disabled = true;
  try {
    await startNewSession();
    showMessageError("");
  } catch (error) {
    await handleChatError(error);
  } finally {
    busy = false;
    clearButton.disabled = false;
  }
}

/* ---------- события ---------- */

authForm.addEventListener("submit", handleAuthSubmit);
authSwitch.addEventListener("click", () => setMode(mode === "login" ? "register" : "login"));
usernameInput.addEventListener("input", () => showFieldError(usernameInput, usernameError, ""));
passwordInput.addEventListener("input", () => showFieldError(passwordInput, passwordError, ""));

chatForm.addEventListener("submit", handleSend);
messageInput.addEventListener("keydown", (event) => {
  // Enter отправляет, Shift+Enter переносит строку
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});
messageInput.addEventListener("input", () => {
  updateCounter();
  autoGrow();
  if (messageError.textContent && !validateMessage(messageInput.value)) showMessageError("");
});

clearButton.addEventListener("click", handleClear);
logoutButton.addEventListener("click", () => logout());

// пока картинки для футера нет, не показываем значок "битого" изображения
const footerMurzya = document.getElementById("footer-murzya");
const hideFooterMurzya = () => {
  footerMurzya.hidden = true;
};
footerMurzya.addEventListener("error", hideFooterMurzya);
// ошибка могла случиться ещё до запуска модуля
if (footerMurzya.complete && footerMurzya.naturalWidth === 0) hideFooterMurzya();

/* ---------- запуск ---------- */

async function init() {
  if (!storage.getToken()) {
    showAuth();
    return;
  }
  try {
    const user = await api.getMe();
    showChat(user.username);
    await openSession();
  } catch (error) {
    if (error.status === 401) logout("Время входа истекло. Войди ещё раз, пожалуйста~");
    else showAuth(error.message);
  }
}

initEasterEggs();
init();
