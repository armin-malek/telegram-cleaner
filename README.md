# 🧹 Telegram Farsi Channel Cleaner

A **Telethon-based userbot** that logs into your Telegram account, scans your joined channels, groups, and bot chats for **Farsi (Persian)** text in their **names**, **usernames**, or (optionally) their **last messages**, and lets you **leave or delete them** easily.

---

## ✨ Features

- 🔐 Logs in as a **user** (not a bot account) via [Telethon](https://github.com/LonamiWebs/Telethon)
- 🕵️ Detects **Farsi characters** in:

  - Channel, group, or bot **names**
  - Channel or bot **usernames**
  - (Optional) The **last message** text

- 🧾 Lists all matched entities in a friendly **CLI interface**
- ✅ All items are **pre-selected** – uncheck the ones you want to **keep**
- 🤖 Supports **channels**, **supergroups**, and **bots**
- 🚫 **Excludes** private 1-on-1 chats with humans
- ⚙️ Modes:

  - `--ui`: Interactive checkbox picker
  - `--interactive`: Yes/No prompt per chat
  - `--leave-all`: Remove everything automatically
  - `--dry-run`: Preview only (no actions taken)

- 🧹 Robust bot deletion (handles pinned, stubborn, or archived bot chats)

---

## ⚙️ Installation

### 1. Clone or download

```bash
git clone https://github.com/yourusername/telegram-farsi-cleaner.git
cd telegram-farsi-cleaner
```

### 2. Install dependencies

```bash
pip install telethon "questionary>=2.0.1"
```

### 3. Get Telegram API credentials

Go to [https://my.telegram.org](https://my.telegram.org) → **API Development Tools**
Create a new app and note your:

- `api_id`
- `api_hash`

---

## 🚀 Usage

### Basic examples

#### List and select interactively (default)

```bash
python farsi_channel_cleaner.py --api-id 123456 --api-hash YOUR_API_HASH --ui
```

#### Also check the last message for Farsi content

```bash
python farsi_channel_cleaner.py --api-id 123456 --api-hash YOUR_API_HASH --ui --check-last-message
```

#### Dry-run mode (no removals, just print matches)

```bash
python farsi_channel_cleaner.py --ui --dry-run
```

#### Leave all matched items automatically

```bash
python farsi_channel_cleaner.py --leave-all
```

---

## 🧠 CLI Options

| Option                 | Description                                                    |
| :--------------------- | :------------------------------------------------------------- |
| `--api-id`             | Your Telegram API ID                                           |
| `--api-hash`           | Your Telegram API Hash                                         |
| `--session`            | Optional session filename (default: `userbot_session`)         |
| `--ui`                 | Interactive checkbox UI (recommended)                          |
| `--interactive`        | Ask Y/n for each chat                                          |
| `--leave-all`          | Leave/delete all matched chats automatically                   |
| `--dry-run`            | Show what would happen, but make no changes                    |
| `--check-last-message` | Include chats where the last message contains Farsi characters |

---

## 🧩 Example Run

```bash
$ python farsi_channel_cleaner.py --ui
🔐 Logged in.
🔍 Scanning your dialogs (channels, groups, bots)...

📃 Matched items (private 1:1 chats excluded):
  1. [CHANNEL] اخبار روز  [id:12345678] {title}
  2. [BOT] قیمت دلار ربات  @dollar_price_bot  [id:87654321] {username}

✔ Uncheck any you want to keep, then press Enter to confirm.

⚠️  Proceeding with removal...
✅ Left channel: اخبار روز
🤖 Removed bot chat: قیمت دلار ربات

✅ Done.
```

---

## 🛡️ Safety & Notes

- **Dry-run first!** Use `--dry-run` to review what would be affected.
- The script **never** touches private 1:1 chats.
- Bots are removed using a multi-step fallback process (unpin → delete history → delete dialog → block/unblock workaround).
- All session data is stored locally in the `.session` file for faster re-logins.

---

## 🧰 Tech Stack

- [Python 3.8+](https://www.python.org/)
- [Telethon](https://github.com/LonamiWebs/Telethon)
- [Questionary](https://github.com/tmbo/questionary)

---

## 📝 License

MIT License © 2025
Feel free to fork, improve, and use it responsibly.
