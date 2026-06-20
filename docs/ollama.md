# Ollama + qwen2.5 — руководство по настройке

Этот документ описывает как запустить CoilGames с локальной языковой моделью через Ollama вместо Google Gemini.

---

## Требования к железу

| Модель | VRAM | Типичная видеокарта |
|---|---|---|
| `qwen2.5:7b` | 8 GB | RTX 3060 Ti, RTX 4060, RTX 3070 |
| `qwen2.5:3b` | 4 GB | RTX 3050, RTX 4050, GTX 1660 Super |
| `qwen2.5:14b` | 16 GB | RTX 3090, RTX 4080 |

Без видеокарты Ollama работает на CPU, но ответы будут медленными (10–60 с вместо 1–5 с).

---

## 1. Установка Ollama

### Windows
Скачайте установщик с официального сайта и запустите:
```
https://ollama.com/download/windows
```
После установки Ollama автоматически запускается как системный сервис на `http://localhost:11434`.

### Linux
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

### macOS
```bash
brew install ollama
ollama serve   # запустить сервер
```

---

## 2. Загрузка модели qwen2.5

```bash
# Рекомендуется для большинства конфигураций (8 GB VRAM)
ollama pull qwen2.5:7b

# Для 4 GB VRAM
ollama pull qwen2.5:3b
```

Загрузка занимает несколько минут — модель весит ~4.7 GB (7b) или ~2 GB (3b).

---

## 3. Проверка

```bash
# Убедиться что сервер работает
curl http://localhost:11434/api/tags

# Быстрый тест на русском
ollama run qwen2.5:7b "Привет, назови 3 популярные настольные игры"
```

Ожидаемый ответ — связный текст на русском языке. Если ответ на английском — модель загружена корректно, но попробуйте задать вопрос явно на русском.

---

## 4. Настройка проекта

В файле `.env` (или `docker-compose.yml` → environment) задайте:

```dotenv
APP_PREFIX__AI__PROVIDER=local
APP_PREFIX__AI__OLLAMA_BASE_URL=http://localhost:11434
APP_PREFIX__AI__OLLAMA_MODEL=qwen2.5:7b
```

> **Внутри Docker:** если приложение запущено в контейнере, а Ollama — на хосте, используйте `http://host.docker.internal:11434` вместо `localhost`.

Остальные AI-параметры не меняются:
```dotenv
APP_PREFIX__AI__RAG_TOP_K=10
APP_PREFIX__AI__RAG_MIN_SIMILARITY=0.3
APP_PREFIX__AI__RAG_RELEVANCE_THRESHOLD=0.010
```

---

## 5. Запуск и проверка в приложении

```bash
# Запустить сервер
uvicorn main:main_app --reload --host 0.0.0.0 --port 8000

# В логах при старте должна появиться строка:
# INFO | AI provider ready (provider=local, model=qwen2.5:7b)
# Если Ollama недоступна — будет WARNING, но приложение всё равно стартует
```

Проверить через API:
```bash
curl -X POST http://localhost:8000/api/v1/chat/send \
  -H "Content-Type: application/json" \
  -H "Cookie: <auth_cookie>" \
  -d '{"mode": "recommend", "message": "Посоветуй игру на двоих на вечер"}'
```

---

## 6. Переключение обратно на Gemini

```dotenv
APP_PREFIX__AI__PROVIDER=gemini
APP_PREFIX__AI__GEMINI_API_KEY=your_key_here
APP_PREFIX__AI__GEMINI_MODEL=gemini-2.0-flash
```

Получить ключ: https://aistudio.google.com/apikey

---

## 7. Устранение неполадок

| Симптом | Причина | Решение |
|---|---|---|
| `WARNING: AI provider health check failed` в логах | Ollama не запущена | Запустите Ollama: `ollama serve` |
| `WARNING: Ollama: модель 'qwen2.5:7b' не найдена` | Модель не загружена | `ollama pull qwen2.5:7b` |
| Медленные ответы (> 30 с) | Работает на CPU | Проверьте, что CUDA/ROCm драйверы установлены |
| Ответы на английском | Модель переключилась на EN | Добавить в запрос: «Отвечай только на русском языке» |
| `502 Bad Gateway` от `/chat/send` | Ollama упала во время работы | Перезапустить Ollama; приложение само восстановится |

### Проверить список загруженных моделей
```bash
ollama list
```

### Логи Ollama (Windows)
```
%LOCALAPPDATA%\Ollama\ollama.log
```

### Логи Ollama (Linux/macOS)
```bash
journalctl -u ollama -f   # systemd
# или
ollama serve 2>&1 | tee ollama.log
```
