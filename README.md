<div align="center">

# 📚 БРС Трекер

**Дисциплины, КМ, сроки и баллы — в одном месте.**

Вкладка событий со сроками, задачи и уведомления «сдать сегодня / завтра».
Ставится на телефон как обычное приложение.

[![Vue 3](https://img.shields.io/badge/Vue-3-42b883?logo=vuedotjs&logoColor=white)](https://vuejs.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178c6?logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab?logo=python&logoColor=white)](https://www.python.org)
[![PWA](https://img.shields.io/badge/Устанавливается-на_телефон-5a5fc8?logo=pwa&logoColor=white)](#-установка-на-телефон)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](#-участие)
[![License MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](#-лицензия)

<img src="docs/screenshots/disciplines.jpg" width="31%" alt="Дисциплины и баллы"> <img src="docs/screenshots/tasks.jpg" width="31%" alt="Задачи"> <img src="docs/screenshots/events.jpg" width="31%" alt="События и сроки">

</div>

## ✨ Что внутри

- **Дисциплины и КМ** — баллы по каждому виду работы (посещения, КТ, экзамен, достижения), шкала с порогами оценок.
- **Допуск и цели** — видно, сколько осталось набрать до зачёта, тройки, четвёрки и пятёрки.
- **События** — вкладка со сроками: что, когда и сколько осталось дней.
- **Задачи** — список дел по дисциплинам, отметка «сделано» в один тап.
- **Уведомления** — push «сдать сегодня» и «сдать завтра», утренняя сводка, вечернее напоминание о завтрашнем, личное напоминание на точное время.
- **Установка на телефон** — PWA: иконка на рабочем столе, полноэкранный режим, работает офлайн.

## 📱 Установка на телефон

1. Открой сайт в браузере на телефоне.
2. Меню браузера → **«Добавить на главный экран»** / **«Установить приложение»**.
3. Готово: иконка на рабочем столе, вход по логину и паролю.

> Уведомления и установка работают только по **https**.

## 🚀 Установка на свой сервер

Нужен Linux-VPS с Docker и плагином `docker compose`. Образ собирает GitHub Actions при каждом пуше в `main` и кладёт его в GHCR, на сервере остаётся только подтянуть его.

**1. Установи** (имя образа строчными буквами):

```bash
git clone https://github.com/ВЛАДЕЛЕЦ/brs-tracker.git /opt/brs
/opt/brs/deploy/install.sh ghcr.io/владелец/brs-tracker
```

Если пакет приватный, сделай его публичным (GitHub → Packages → Package settings → Change visibility) или один раз выполни `docker login ghcr.io`.

**2. Настрой** `/opt/brs/deploy/.env`, затем запусти `/opt/brs/deploy/update.sh`:

| Переменная | Что это |
| --- | --- |
| `VAPID_SUBJECT` | твоя почта в виде `mailto:you@example.com`, нужна службам push |
| `REG_CODE` | код регистрации; пусто — регистрация открыта всем |
| `ADMIN_LOGIN` | логин, который видит админку |
| `COOKIE_SECURE` | `true`, если сайт открыт по https (так и должно быть) |

**3. Подключи https.** Приложение слушает только `127.0.0.1:8000`. Проще всего Caddy, он сам выпустит сертификат:

```
brs.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

### Обновление

- **Кнопкой:** в админке (владелец) → вкладка «Сервер» → **«Обновить сайт»**. Раз в минуту cron замечает запрос, на время работ показывается страница «Технические работы», и сайт поднимается новым.
- **Руками:** `/opt/brs/deploy/update.sh`.
- **Бэкап базы:** кнопка в админке или `docker compose -f /opt/brs/deploy/docker-compose.yml cp brs:/data/brs.db ./brs.db`.

База, ключи push и настройки лежат в томе `brs_brs-data` и при обновлениях не трогаются.

## 🗺️ Дальше

- [ ] **Импорт из «Пульса» / СДО** — чтобы не переносить дисциплины, КМ и сроки руками. Если умеешь — ты герой, смотри [участие](#-участие).
- [ ] Автосинхронизация изменений расписания.

## 🤝 Участие

Открыт для пул-реквестов — можно вайбкодить что угодно: фичи, импорт из Пульса/СДО, дизайн, фиксы.

1. Форкни репозиторий и создай ветку `feat/что-делаем`.
2. Сделай изменение. Главное — **чтобы задачи и сроки было удобно отслеживать**: не усложняй интерфейс, проверь на телефонном экране.
3. Проверь, что ничего не сломалось:

   ```bash
   cd frontend && npm run typecheck && npm run build
   cd backend && pytest
   ```

4. Открой пул-реквест — я посмотрю и приму.

Баги и идеи оформляй в [issues](../../issues).

<details>
<summary><b>Как запустить локально</b></summary>

```bash
# API на :8000
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Интерфейс на :5173 (/api проксируется на бэкенд)
cd frontend
npm install
npm run dev
```

Готовая сборка фронтенда лежит в `backend/static`, поэтому для сервера Node.js не нужен.
Подробности развёртывания, уведомлений и структуры кода — в [AGENTS.md](AGENTS.md).

</details>

## 🛠 Технологии

**Frontend:** Vue 3 · TypeScript · Vite · Pinia · lucide · PWA/Service Worker
**Backend:** FastAPI · SQLAlchemy 2 · Alembic · SQLite · Web Push

## 📄 Лицензия

MIT