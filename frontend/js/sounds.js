// Звуки Мурзи: спокойное мурчание или недовольное ворчание, по полю mood из ответа бэкенда

const SOUNDS = {
  calm: [1, 2, 3, 4, 5, 6].map((n) => `sounds/calm${n}.ogg`),
  mad: [1, 2, 3, 4, 5].map((n) => `sounds/mad${n}.ogg`),
};
const STORAGE_KEY = "murtelecom_sound";
const VOLUME = 0.6;

let enabled = localStorage.getItem(STORAGE_KEY) !== "off";
let lastFile = "";

export function isSoundOn() {
  return enabled;
}

export function setSoundOn(value) {
  enabled = value;
  localStorage.setItem(STORAGE_KEY, value ? "on" : "off");
}

export function playMood(mood = "calm") {
  if (!enabled) return;
  const files = SOUNDS[mood] ?? SOUNDS.calm;
  // не повторяем один и тот же звук два раза подряд
  const choices = files.filter((file) => file !== lastFile);
  lastFile = choices[Math.floor(Math.random() * choices.length)];
  const audio = new Audio(lastFile);
  audio.volume = VOLUME;
  // браузер может запретить звук, пока человек не кликнул по странице: тогда просто молчим
  audio.play().catch(() => {});
}
