"""Запуск нейросети Мурзи на своём компьютере.

Запускает llama-server из официального llama.cpp (OpenAI-совместимый API) с моделью
Qwen3-4B-Instruct-2507, ждёт, пока она загрузится в видеокарту, и перезапускает её, если упала.
Бэкенд на сервере ходит сюда через WireGuard: http://10.88.0.2:8811/v1/chat/completions

    python server.py                      # всё по умолчанию
    python server.py --dir F:/murzya-llm --port 8811
"""

import argparse
import secrets
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

MODEL_FILE = "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"


def read_api_key(folder: Path) -> str:
    key_file = folder / "api-key.txt"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(24), encoding="utf-8")
        print(f"Создан новый ключ API: {key_file} - впиши его в LLM_API_KEY на сервере")
    return key_file.read_text(encoding="utf-8").strip()


def wait_until_ready(port: int, process: subprocess.Popen, timeout: float = 180) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and process.poll() is None:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as response:
                if response.status == 200:
                    return True
        except OSError:
            pass  # ещё грузится: сервер отвечает 503 или вовсе не слушает порт
        time.sleep(1)
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Нейросеть Мурзи (llama.cpp + Qwen3-4B)")
    parser.add_argument("--dir", default="F:/murzya-llm", help="папка с bin/ и models/")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8811)
    parser.add_argument("--ctx", type=int, default=4608, help="контекст одного собеседника в токенах")
    parser.add_argument("--parallel", type=int, default=6, help="сколько людей модель обслуживает одновременно")
    args = parser.parse_args()

    folder = Path(args.dir)
    exe = folder / "bin" / "llama-server.exe"
    model = folder / "models" / MODEL_FILE
    for path in (exe, model):
        if not path.exists():
            sys.exit(f"Не найден {path}")

    command = [
        str(exe), "-m", str(model),
        "--alias", "murzya",
        "-ngl", "99",  # все слои модели в видеокарту
        # общий контекст делится на слоты: каждый слот - один собеседник, ответы считаются пачкой
        "-c", str(args.ctx * args.parallel),
        "-np", str(args.parallel),
        # кэш внимания в 8 бит вместо 16: вдвое меньше видеопамяти на слоты, качество почти не меняется
        "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0",
        "--jinja",  # шаблон чата из самой модели
        "--host", args.host, "--port", str(args.port),
        "--api-key", read_api_key(folder),
    ]

    while True:
        print("Запускаю llama-server…")
        process = subprocess.Popen(command)
        try:
            if wait_until_ready(args.port, process):
                print(f"Мурзя готов: http://{args.host}:{args.port}/v1/chat/completions")
            code = process.wait()
        except KeyboardInterrupt:
            print("Останавливаю…")
            process.terminate()
            process.wait(timeout=10)
            return
        print(f"llama-server завершился с кодом {code}, перезапуск через 5 секунд")
        time.sleep(5)


if __name__ == "__main__":
    main()
