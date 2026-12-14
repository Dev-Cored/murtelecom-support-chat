export const MAX_MESSAGE_LENGTH = 1000;

// те же правила, что в схемах бэкенда (app/schemas.py)
const USERNAME_PATTERN = /^[A-Za-z0-9_]+$/;

export function validateMessage(text) {
  const trimmed = text.trim();
  if (!trimmed) return "Сообщение пустое. Напиши хотя бы пару слов~";
  if (trimmed.length > MAX_MESSAGE_LENGTH) {
    return `Слишком длинно: Мурзя читает не больше ${MAX_MESSAGE_LENGTH} символов`;
  }
  return "";
}

export function validateUsername(username) {
  const value = username.trim();
  if (!value) return "Введи логин";
  if (value.length < 3 || value.length > 32) return "Логин: от 3 до 32 символов";
  if (!USERNAME_PATTERN.test(value)) return "Только латинские буквы, цифры и _";
  return "";
}

export function validatePassword(password) {
  if (!password) return "Введи пароль";
  if (!password.trim()) return "Пароль не может состоять из пробелов";
  if (password.length < 6) return "Пароль: не меньше 6 символов";
  if (password.length > 64) return "Пароль: не больше 64 символов";
  return "";
}

export function showFieldError(input, errorElement, message) {
  errorElement.textContent = message;
  input.classList.toggle("is-invalid", Boolean(message));
  input.setAttribute("aria-invalid", message ? "true" : "false");
}
