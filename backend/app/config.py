from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    # значения берутся из переменных окружения или из файла backend/.env
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = f"sqlite:///{ROOT / 'brs.db'}"
    reg_code: str = ""  # пусто: регистрация открыта всем
    cookie_secure: bool = False  # true, если сайт открыт по https
    static_dir: Path = ROOT / "static"
    vapid_subject: str = "mailto:admin@example.com"  # твоя почта, нужна службам push (для iPhone лучше настоящая)
    admin_login: str = "admin"  # этот логин видит список пользователей и может выдать временный пароль
    scheduler: bool = True  # фоновая отправка уведомлений
    update_flag: Path = Path("/data/update.request")  # метку ставит кнопка «Обновить сайт», её читает скрипт на сервере
    # Датацентры блокируются на стороне МИРЭА (DDoS-Guard): без прокси с нормальным IP
    # вход в Пульс и выгрузка баллов с сервера не работают. Формат: http://host:port или socks5://host:port
    mirea_proxy: str = ""


settings = Settings()
