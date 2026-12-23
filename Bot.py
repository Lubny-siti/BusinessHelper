import json
import os
import time
import urllib.parse
import urllib.request

STATE_FILE = "state.json"

TOKEN = os.environ.get("BOT_TOKEN") or input("Введи токен бота: ").strip()
API = f"https://api.telegram.org/bot{TOKEN}/"

users = {}


def load_state():
    if not os.path.exists(STATE_FILE):
        return {"owner_id": None, "offset": 0}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {
                "owner_id": data.get("owner_id"),
                "offset": data.get("offset", 0),
            }
    except Exception:
        return {"owner_id": None, "offset": 0}


def save_state(state):
    tmp_file = STATE_FILE + ".tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, STATE_FILE)


def telegram(method, data=None):
    body = urllib.parse.urlencode(data or {}).encode()
    req = urllib.request.Request(API + method, data=body)
    with urllib.request.urlopen(req, timeout=45) as response:
        return json.loads(response.read())


def send(chat_id, text, keyboard=None):
    data = {"chat_id": chat_id, "text": text}
    if keyboard:
        data["reply_markup"] = json.dumps(keyboard)
    telegram("sendMessage", data)


def main():
    state = load_state()
    owner_id = state["owner_id"]
    offset = state["offset"]

    print(f"SmartBiz працює! owner_id={owner_id}, offset={offset}")

    menu = {
        "keyboard": [
            [{"text": "🛠 Послуги"}, {"text": "💰 Ціни"}],
            [{"text": "📝 Залишити заявку"}],
            [{"text": "☎️ Контакти"}],
        ],
        "resize_keyboard": True,
    }

    contact_keyboard = {
        "keyboard": [
            [{"text": "📱 Поділитися номером", "request_contact": True}],
            [{"text": "❌ Скасувати"}],
        ],
        "resize_keyboard": True,
        "one_time_keyboard": True,
    }

    while True:
        try:
            updates = telegram("getUpdates", {"offset": offset, "timeout": 30})

            for update in updates.get("result", []):
                offset = update["update_id"] + 1
                state["offset"] = offset
                save_state(state)

                msg = update.get("message", {})
                chat = msg.get("chat", {})
                chat_id = chat.get("id")
                text = msg.get("text", "")
                contact = msg.get("contact")

                if not chat_id:
                    continue

                if text == "/setowner":
                    owner_id = chat_id
                    state["owner_id"] = owner_id
                    save_state(state)
                    send(chat_id, "✅ Ви призначені власником бота!", menu)
                    continue

                if text == "/start":
                    users.pop(chat_id, None)
                    send(
                        chat_id,
                        "Вітаю! 👋\nЯ SmartBiz — помічник бізнесу.\nОберіть потрібний розділ:",
                        menu,
                    )
                    continue

                if text in ("/cancel", "❌ Скасувати"):
                    users.pop(chat_id, None)
                    send(chat_id, "Заявку скасовано.", menu)
                    continue

                if text == "🛠 Послуги":
                    send(chat_id, "Тут буде список послуг підприємця.", menu)
                    continue

                if text == "💰 Ціни":
                    send(chat_id, "Тут буде прайс-лист.", menu)
                    continue

                if text == "☎️ Контакти":
                    send(chat_id, "Контакти підприємця будуть тут.", menu)
                    continue

                if text == "📝 Залишити заявку":
                    users[chat_id] = {"step": "service"}
                    send(
                        chat_id,
                        "Яка послуга вас цікавить?",
                        {"keyboard": [[{"text": "❌ Скасувати"}]], "resize_keyboard": True},
                    )
                    continue

                if chat_id not in users:
                    send(chat_id, "Оберіть розділ у меню.", menu)
                    continue

                user = users[chat_id]
                step = user["step"]

                if step == "service":
                    user["service"] = text
                    user["step"] = "name"
                    send(chat_id, "Як вас звати?")

                elif step == "name":
                    user["name"] = text
                    user["step"] = "phone"
                    send(chat_id, "Поділіться номером телефону кнопкою нижче.", contact_keyboard)

                elif step == "phone":
                    if contact:
                        if contact.get("user_id") != chat_id:
                            send(chat_id, "Будь ласка, надішліть саме свій контакт.")
                            continue
                        user["phone"] = contact.get("phone_number")
                    else:
                        user["phone"] = text

                    user["step"] = "details"
                    send(
                        chat_id,
                        "Опишіть детальніше, що вам потрібно.",
                        {"keyboard": [[{"text": "❌ Скасувати"}]], "resize_keyboard": True},
                    )

                elif step == "details":
                    user["details"] = text
                    user["step"] = "confirm"

                    summary = (
                        "Перевірте вашу заявку:\n\n"
                        f"Послуга: {user['service']}\n"
                        f"Ім'я: {user['name']}\n"
                        f"Телефон: {user['phone']}\n"
                        f"Деталі: {user['details']}\n\n"
                        "Надіслати заявку?"
                    )
                    keyboard = {
                        "keyboard": [
                            [{"text": "✅ Підтвердити"}],
                            [{"text": "❌ Скасувати"}],
                        ],
                        "resize_keyboard": True,
                    }
                    send(chat_id, summary, keyboard)

                elif step == "confirm":
                    if text == "✅ Підтвердити":
                        if owner_id:
                            application = (
                                "🔔 НОВА ЗАЯВКА!\n\n"
                                f"Послуга: {user['service']}\n"
                                f"Ім'я: {user['name']}\n"
                                f"Телефон: {user['phone']}\n"
                                f"Деталі: {user['details']}\n"
                                f"Telegram ID: {chat_id}"
                            )
                            send(owner_id, application)
                            send(chat_id, "✅ Заявку відправлено! Дякуємо.", menu)
                        else:
                            send(
                                chat_id,
                                "Заявка заповнена, але власник ще не налаштував сповіщення.",
                                menu,
                            )
                        users.pop(chat_id, None)
                    else:
                        send(chat_id, "Натисніть «Підтвердити» або «Скасувати».")

        except Exception as error:
            print("Помилка:", error)
            time.sleep(5)


if __name__ == "__main__":
    main()
