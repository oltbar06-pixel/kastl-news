#!/usr/bin/env python3
"""Автопубликация новостей канала Касл в Telegram @kastl_tv.

Читает posts.json (список постов) и journal.json (уже опубликованные id),
публикует в Telegram фото с подписью для постов, у которых дата — сегодня по
Москве, а время выхода уже наступило.

Поле img поста: путь к локальному файлу от корня репозитория ИЛИ URL
(http/https). URL Telegram скачивает сам — файлы хранить не нужно.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent.parent
POSTS_FILE = ROOT / "posts.json"
JOURNAL_FILE = ROOT / "journal.json"

CHAT_ID = "@kastl_tv"
API_URL = "https://api.telegram.org/bot{token}/sendPhoto"
MSK = ZoneInfo("Europe/Moscow")


def load_posts():
    with POSTS_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def load_journal():
    if not JOURNAL_FILE.exists():
        return {}
    with JOURNAL_FILE.open(encoding="utf-8") as f:
        return json.load(f)


def send_photo(token, img, caption):
    url = API_URL.format(token=token)
    data = {"chat_id": CHAT_ID, "caption": caption}
    if img.startswith("http://") or img.startswith("https://"):
        # Telegram скачает картинку по ссылке сам
        return requests.post(url, data={**data, "photo": img}, timeout=120)
    with (ROOT / img).open("rb") as photo:
        return requests.post(url, data=data, files={"photo": photo}, timeout=120)


def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        print("ОШИБКА: переменная окружения BOT_TOKEN не задана.")
        sys.exit(1)

    posts = load_posts()
    journal = load_journal()

    now_msk = datetime.now(MSK)
    today = now_msk.date().isoformat()
    print(f"Сегодня по МСК: {today}, сейчас {now_msk:%H:%M}.")

    published = 0
    for post in posts:
        pid = post["id"]

        if post["date"] != today:
            continue
        if (now_msk.hour, now_msk.minute) < (int(post["hh"]), int(post["mm"])):
            continue
        if pid in journal:
            print(f"Пост {pid} уже опубликован, пропускаю.")
            continue

        img = post["img"]
        print(f"Публикую пост {pid} (время выхода {int(post['hh']):02d}:{int(post['mm']):02d} МСК)...")

        resp = send_photo(token, img, post["text"])
        data = resp.json()
        if not data.get("ok"):
            print(
                f"ОШИБКА Telegram для поста {pid}: "
                f"{data.get('error_code')} {data.get('description')}"
            )
            sys.exit(1)

        journal[pid] = now_msk.isoformat()
        published += 1
        print(f"Пост {pid} опубликован.")

    if published:
        with JOURNAL_FILE.open("w", encoding="utf-8") as f:
            json.dump(journal, f, ensure_ascii=False, indent=2)
        print(f"Журнал обновлён: добавлено {published} записей.")
    else:
        print("Новых постов к публикации нет.")


if __name__ == "__main__":
    main()
