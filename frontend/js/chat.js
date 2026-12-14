const messagesBox = document.getElementById("messages");
const input = document.getElementById("message-input");
const sendButton = document.getElementById("send-btn");

export const GREETING = "Мур~ Привет-привет! Это Мурзя из Муртелекома *машет лапкой* Чем помочь? :3";

let typingElement = null;

function formatTime(isoString) {
  const date = isoString ? new Date(isoString) : new Date();
  return date.toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
}

// "*машет лапкой*" превращается в курсив. Текст вставляется через textContent,
// поэтому HTML из сообщения не выполнится
function fillText(paragraph, text) {
  text.split(/(\*[^*]+\*)/).forEach((part) => {
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      const em = document.createElement("em");
      em.textContent = part.slice(1, -1);
      paragraph.append(em);
    } else if (part) {
      paragraph.append(document.createTextNode(part));
    }
  });
}

export function scrollToBottom() {
  messagesBox.scrollTop = messagesBox.scrollHeight;
}

export function addMessage({ sender, text, created_at: createdAt }) {
  const bubble = document.createElement("div");
  bubble.className = `msg msg--${sender}`;

  const paragraph = document.createElement("p");
  fillText(paragraph, text);

  const time = document.createElement("time");
  time.textContent = formatTime(createdAt);
  if (createdAt) time.dateTime = createdAt;

  bubble.append(paragraph, time);
  messagesBox.append(bubble);
  scrollToBottom();
}

export function addNotice(text) {
  const notice = document.createElement("p");
  notice.className = "msg msg--system";
  notice.textContent = text;
  messagesBox.append(notice);
  scrollToBottom();
}

export function clearMessages() {
  messagesBox.replaceChildren();
}

export function showTyping(visible) {
  if (visible) {
    typingElement = document.createElement("div");
    typingElement.className = "typing";
    typingElement.innerHTML =
      '<span class="typing__dots" aria-hidden="true"><i></i><i></i><i></i></span> Мурзя печатает лапками';
    messagesBox.append(typingElement);
    scrollToBottom();
  } else if (typingElement) {
    typingElement.remove();
    typingElement = null;
  }
}

// пока Мурзя "печатает", отправить новое сообщение нельзя
export function setBusy(busy) {
  input.disabled = busy;
  sendButton.disabled = busy;
  if (!busy) input.focus();
}
