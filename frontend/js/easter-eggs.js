const HANG_STEPS = [
  "Мурзя играется с кабелем…",
  "Кабель запутался в клубочек…",
  "Мурзя пробует оптоволокно на вкус…",
  "Ой. Кажется, что-то хрустнуло…",
  "Мурзя делает вид, что он тут ни при чём…",
  "Распутываем лапками…",
  "Ищем, куда закатился сигнал…",
  "Почти распутали… нет, снова запутали…",
];

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// фейковое зависание после второй обиды

export const HANG_DELAY = 5000; // время прочитать угрозу, прежде чем "пропадёт интернет"

export async function fakeHang(duration = 16000) {
  const overlay = document.createElement("div");
  overlay.className = "hang";
  overlay.setAttribute("role", "alert");
  // разметка постоянная, пользовательских данных в ней нет
  overlay.innerHTML = `
    <div class="hang__box">
      <svg class="hang__yarn" viewBox="0 0 80 80" aria-hidden="true">
        <circle cx="40" cy="40" r="30" fill="var(--nose)"/>
        <path d="M14 30q26 10 52-8M12 44q30 8 56-10M18 58q24 2 46-18M30 12q-6 30 10 58M48 11q-12 28 4 58"
              stroke="var(--ink)" stroke-width="2.5" fill="none" stroke-linecap="round"/>
      </svg>
      <p class="hang__title">Соединение потеряно</p>
      <p class="hang__status">${HANG_STEPS[0]}</p>
      <div class="hang__bar"><span class="hang__fill"></span></div>
      <p class="hang__percent">0%</p>
    </div>`;
  document.body.append(overlay);
  document.body.classList.add("is-hanging");

  const status = overlay.querySelector(".hang__status");
  const fill = overlay.querySelector(".hang__fill");
  const percent = overlay.querySelector(".hang__percent");
  let value = 0;
  const startedAt = Date.now();
  const timer = setInterval(() => {
    // прогресс ползёт рывками, иногда откатывается назад и застревает на 99%
    const step = Math.random() < 0.15 ? -Math.floor(Math.random() * 10) : Math.floor(Math.random() * 8);
    value = Math.max(0, Math.min(99, value + step));
    percent.textContent = `${value}%`;
    fill.style.width = `${value}%`;
    const progress = (Date.now() - startedAt) / duration;
    status.textContent = HANG_STEPS[Math.min(HANG_STEPS.length - 1, Math.floor(progress * HANG_STEPS.length))];
  }, 600);

  await wait(duration);
  clearInterval(timer);
  overlay.remove();
  document.body.classList.remove("is-hanging");
}

// Мурзя просыпается, если потыкать его 5 раз

const AWAKE_CAPTION = "Ну чего тебе?! Я сплю! *сонно трёт глазки лапкой*";

export function wakeCat(caption = AWAKE_CAPTION) {
  const art = document.querySelector(".hero__art");
  if (!art || art.classList.contains("is-awake")) return;
  const figcaption = art.querySelector("figcaption");
  const sleepCaption = figcaption.textContent;
  art.classList.add("is-awake");
  figcaption.textContent = caption;
  setTimeout(() => {
    art.classList.remove("is-awake");
    figcaption.textContent = sleepCaption;
  }, 4000);
}

function initSleepyCat() {
  const art = document.querySelector(".hero__art");
  if (!art) return;
  let clicks = 0;
  let resetTimer;

  art.addEventListener("click", () => {
    if (art.classList.contains("is-awake")) return;
    clicks += 1;
    clearTimeout(resetTimer);
    resetTimer = setTimeout(() => (clicks = 0), 1500);
    art.classList.remove("is-poked");
    void art.offsetWidth; // перезапуск анимации "тык"
    art.classList.add("is-poked");
    if (clicks < 5) return;

    clicks = 0;
    wakeCat();
  });
}

// код Konami: вверх вверх вниз вниз влево вправо влево вправо B A

const KONAMI = ["ArrowUp", "ArrowUp", "ArrowDown", "ArrowDown", "ArrowLeft", "ArrowRight",
  "ArrowLeft", "ArrowRight", "KeyB", "KeyA"];

function showToast(text) {
  const toast = document.createElement("p");
  toast.className = "toast";
  toast.setAttribute("role", "status");
  toast.textContent = text;
  document.body.append(toast);
  setTimeout(() => toast.remove(), 4500);
}

export function pawRain(text = "Секретный тариф «Мурнадзор» активирован: заблокировано всё, кроме котиков") {
  for (let i = 0; i < 28; i += 1) {
    const paw = document.createElement("span");
    paw.className = "paw-drop";
    paw.style.left = `${Math.random() * 100}vw`;
    paw.style.animationDelay = `${Math.random() * 1.5}s`;
    paw.style.animationDuration = `${2 + Math.random() * 2}s`;
    paw.style.setProperty("--turn", `${Math.random() * 360}deg`);
    document.body.append(paw);
    setTimeout(() => paw.remove(), 5000);
  }
  showToast(text);
}

export function openRegistry() {
  const registry = document.querySelector(".registry");
  if (registry) registry.open = true;
}

// эффекты, которые может включить нейросеть (список совпадает с EFFECTS в app/llm.py)
const LLM_EFFECTS = {
  paw_rain: () => pawRain("Мурзя устроил дождь из лапок :3"),
  wake_cat: () => {
    wakeCat("Я не сплю! Я просто медленно моргаю~");
    showToast("Мурзя проснулся на главной странице");
  },
  open_registry: () => {
    openRegistry();
    showToast("Мурзя открыл «Реестр Мурнадзора» внизу страницы");
  },
};

export function runEffect(name) {
  LLM_EFFECTS[name]?.();
}

function initKonami() {
  let position = 0;
  document.addEventListener("keydown", (event) => {
    if (event.target instanceof Element && event.target.matches("input, textarea")) return;
    position = event.code === KONAMI[position] ? position + 1 : Number(event.code === KONAMI[0]);
    if (position === KONAMI.length) {
      position = 0;
      pawRain();
    }
  });
}

// вкладка скучает, пока ты на другой

function initTabTitle() {
  const title = document.title;
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      document.title = "Мурзя скучает… Вернись >~<";
    } else {
      document.title = "Ура, вернулся! :3";
      setTimeout(() => (document.title = title), 2000);
    }
  });
}

function greetConsole() {
  console.log(
    "%cМурнадзор следит за консолью 👀",
    "font: 700 20px sans-serif; color: #ff9f1c; text-shadow: 1px 1px 0 #1f2340;",
  );
  console.log("Ищешь баги? Их нет. У нас всё работает~ — Мурзя");
}

export function initEasterEggs() {
  initSleepyCat();
  initKonami();
  initTabTitle();
  greetConsole();
}
