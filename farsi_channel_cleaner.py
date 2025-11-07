#!/usr/bin/env python3
"""
Telegram userbot: list channels, groups, and bots that have Farsi characters
in their TITLE/USERNAME (always), and optionally in their LAST MESSAGE
(when --check-last-message is passed); then leave/remove them via CLI.

Private 1:1 chats (non-bot DMs) are EXCLUDED.

Requires:
  pip install telethon "questionary>=2.0.1"

Examples:
  # Title/username only
  python farsi_channel_cleaner.py --api-id 123456 --api-hash YOUR_API_HASH --ui

  # Also check the last message text
  python farsi_channel_cleaner.py --api-id 123456 --api-hash YOUR_API_HASH --ui --check-last-message
"""

import asyncio
import os
import re
import sys
import argparse
from typing import List, Dict, Any, Tuple, Optional

# --- Windows event loop compatibility ---
if sys.platform.startswith("win"):
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # type: ignore[attr-defined]
    except Exception:
        pass

from telethon import TelegramClient, functions
from telethon.tl import types
from telethon.tl.functions.channels import LeaveChannelRequest
from telethon.tl.functions.contacts import BlockRequest, UnblockRequest
from telethon.errors.rpcerrorlist import ChatAdminRequiredError

try:
    import questionary  # >= 2.0.1 recommended for ask_async
except ImportError:
    print('Please install dependencies first:\n  pip install telethon "questionary>=2.0.1"')
    sys.exit(1)

# Persian/Arabic Unicode ranges commonly appearing in Farsi text
FARSI_REGEX = re.compile(
    r'[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]'
)

# ------------------------- helpers -------------------------

def has_farsi(text: Optional[str]) -> bool:
    return bool(text and FARSI_REGEX.search(text))

def title_has_farsi(title: str) -> bool:
    return has_farsi(title)

def classify_kind(dlg) -> Optional[str]:
    """
    Returns one of: 'bot' | 'channel' | 'group'
    Returns None for private non-bot 1:1 chats (which we exclude).
    """
    entity = dlg.entity
    if isinstance(entity, types.User) and entity.bot:
        return "bot"
    if getattr(dlg, "is_channel", False):
        return "channel"  # includes megagroups
    if getattr(dlg, "is_group", False):
        return "group"    # classic small groups
    return None           # exclude private human DM

def build_choice_label(dlg, kind: str, reason: str) -> str:
    """
    Label for the checkbox list:
    [KIND] Name  @username  [id:...]  {reason:title|username|last-message}
    """
    entity = dlg.entity
    username = getattr(entity, "username", None)
    parts = [f"[{kind.upper()}]", dlg.name or "(no title)"]
    if username:
        parts.append(f"@{username}")
    parts.append(f"[id:{entity.id}]")
    parts.append(f"{{{reason}}}")
    return "  ".join(parts)

async def fetch_last_message_text(client: TelegramClient, dlg) -> Optional[str]:
    """Return the text of the last message in a dialog (None if no text)."""
    try:
        msg = await client.get_messages(dlg.entity, limit=1)
        if msg and msg[0]:
            return msg[0].message or None
    except Exception:
        return None
    return None

# ------------------------- scanning -------------------------

async def find_farsi_entities(client: TelegramClient, check_last_message: bool) -> List[Tuple[Any, str, str]]:
    """
    Scan dialogs and return a list of tuples: (dialog, kind, reason)
      kind: 'channel' | 'group' | 'bot'
      reason: 'title' | 'username' | 'last-message'
    Included if:
      - Title/name contains Farsi, OR
      - Username contains Farsi, OR
      - (optional via flag) Last message text contains Farsi
    Private non-bot DMs are excluded entirely.
    """
    matches: List[Tuple[Any, str, str]] = []

    print("🔍 Scanning your dialogs (channels, groups, bots)...")
    async for dlg in client.iter_dialogs():
        kind = classify_kind(dlg)
        if kind is None:
            continue  # exclude private non-bot DMs

        entity = dlg.entity

        # 1) Title
        if title_has_farsi(dlg.name or ""):
            matches.append((dlg, kind, "title"))
            continue

        # 2) Username (for bots/channels/groups with @handle)
        username = getattr(entity, "username", "")
        if username and has_farsi(username):
            matches.append((dlg, kind, "username"))
            continue

        # 3) Last message text (optional)
        if check_last_message:
            last_text = await fetch_last_message_text(client, dlg)
            if has_farsi(last_text):
                matches.append((dlg, kind, "last-message"))

    return matches

# ------------------------- UI -------------------------

async def checkbox_select(dialogs_with_meta: List[Tuple[Any, str, str]]) -> List[Tuple[Any, str, str]]:
    """
    Show an async checkbox UI with all items pre-checked.
    Returns the subset the user kept checked (i.e., to be removed/left).
    """
    choices = []
    label_to_item: Dict[str, Tuple[Any, str, str]] = {}

    for dlg, kind, reason in dialogs_with_meta:
        label = build_choice_label(dlg, kind, reason)
        label_to_item[label] = (dlg, kind, reason)
        choices.append(questionary.Choice(title=label, checked=True))

    q = questionary.checkbox(
        "Uncheck any items you want to KEEP. Submit to leave/delete the rest.",
        choices=choices,
        validate=lambda sel: True,
    )

    if hasattr(q, "ask_async"):
        answer = await q.ask_async()
    else:
        answer = await asyncio.to_thread(lambda: q.ask())

    if answer is None:
        print("Aborted.")
        return []

    return [label_to_item[label] for label in answer]

# ------------------------- actions -------------------------

async def _robust_delete_bot_chat(client: TelegramClient, entity):
    """
    Robustly remove a bot dialog:
      1) Unpin dialog (if pinned)
      2) Delete all history with revoke=True
      3) delete_dialog()
      4) Fallback: block -> delete history -> unblock
    """
    try:
        # 1) Unpin the dialog (in case it's pinned and resists removal)
        try:
            await client(functions.messages.ToggleDialogPinRequest(peer=entity, pinned=False))
        except Exception:
            pass  # not fatal

        # 2) Delete full history
        try:
            await client(functions.messages.DeleteHistoryRequest(
                peer=entity,
                max_id=0,
                revoke=True,
                just_clear=False
            ))
        except Exception:
            pass  # try dialog removal anyway

        # 3) Remove dialog
        try:
            await client.delete_dialog(entity)
            return True
        except Exception:
            pass

        # 4) Fallback: block → delete history → unblock
        try:
            await client(BlockRequest(entity))
            await client(functions.messages.DeleteHistoryRequest(
                peer=entity, max_id=0, revoke=True, just_clear=False
            ))
            await client(UnblockRequest(entity))
            # Try removing dialog again
            await client.delete_dialog(entity)
            return True
        except Exception:
            return False

    except Exception:
        return False

async def leave_or_remove(client: TelegramClient, targets: List[Tuple[Any, str, str]]):
    """
    Leave channels/megagroups, leave classic groups, or robustly delete bot chats.
    - channel: LeaveChannelRequest
    - group  : messages.DeleteChatUserRequest(chat_id=..., user_id='me')
    - bot    : unpin -> delete history -> delete dialog (fallback: block-delete-unblock)
    """
    removed = 0
    for dlg, kind, _reason in targets:
        try:
            if kind == "bot":
                ok = await _robust_delete_bot_chat(client, dlg.entity)
                if ok:
                    print(f"🤖 Removed bot chat: {dlg.name}")
                    removed += 1
                else:
                    print(f"❌ Failed to remove bot chat: {dlg.name}")
            elif kind == "channel":
                await client(LeaveChannelRequest(dlg.entity))
                print(f"✅ Left channel: {dlg.name}")
                removed += 1
            elif kind == "group":
                await client(functions.messages.DeleteChatUserRequest(
                    chat_id=dlg.entity.id,
                    user_id='me'
                ))
                print(f"✅ Left group: {dlg.name}")
                removed += 1
        except ChatAdminRequiredError:
            print(f"⚠️ Cannot leave {dlg.name} (admin rights needed).")
        except Exception as e:
            print(f"❌ Failed for {dlg.name}: {e}")

    print(f"\nSummary: {removed} item(s) removed.")

# ------------------------- main -------------------------

async def main():
    parser = argparse.ArgumentParser(
        description="List (and optionally leave/remove) Telegram channels/groups/bots with Farsi in title/username; optionally also scan last message text. Private chats excluded."
    )
    parser.add_argument("--api-id", type=int, default=int(os.getenv("TG_API_ID", "0")),
                        help="Telegram API ID (or set TG_API_ID)")
    parser.add_argument("--api-hash", type=str, default=os.getenv("TG_API_HASH", ""),
                        help="Telegram API Hash (or set TG_API_HASH)")
    parser.add_argument("--session", type=str, default=os.getenv("TG_SESSION", "userbot_session"),
                        help="Session name/path (default: userbot_session)")
    parser.add_argument("--ui", action="store_true",
                        help="Open a checkbox UI (all selected by default; unselect to KEEP).")
    parser.add_argument("--interactive", action="store_true",
                        help="Prompt Y/n for each item (defaults to Yes).")
    parser.add_argument("--leave-all", action="store_true",
                        help="Leave/remove all matched items without prompting.")
    parser.add_argument("--dry-run", action="store_true",
                        help="List only; make no changes.")
    parser.add_argument("--check-last-message", action="store_true",
                        help="Also include items where the LAST MESSAGE contains Farsi characters.")
    args = parser.parse_args()

    if not args.api_id or not args.api_hash:
        print("❌ Provide --api-id and --api-hash (or set TG_API_ID / TG_API_HASH).")
        sys.exit(1)

    client = TelegramClient(args.session, args.api_id, args.api_hash)

    # First run will ask for phone number & login code.
    await client.start()
    print("🔐 Logged in.\n")

    matches = await find_farsi_entities(client, check_last_message=args.check_last_message)

    if not matches:
        scope = "title/username/last message" if args.check_last_message else "title/username"
        print(f"No channels/groups/bots with Farsi found ({scope}).")
        await client.disconnect()
        return

    print("\n📃 Matched items (private 1:1 chats excluded):")
    for i, (dlg, kind, reason) in enumerate(matches, start=1):
        print(f"{i:>3}. {build_choice_label(dlg, kind, reason)}")
    print(f"\nTotal matched: {len(matches)}\n")

    to_remove: List[Tuple[Any, str, str]] = []

    if args.leave_all:
        to_remove = matches
    elif args.ui:
        to_remove = await checkbox_select(matches)
    elif args.interactive:
        for dlg, kind, reason in matches:
            ans = input(f"Remove '{dlg.name}' ({kind}, reason={reason})? [Y/n]: ").strip().lower()
            if ans in ("", "y", "yes"):
                to_remove.append((dlg, kind, reason))
    else:
        print("Tip: use --ui for a checkbox picker, or --leave-all for no prompt.")
        await client.disconnect()
        return

    if not to_remove:
        print("Nothing selected to remove.")
        await client.disconnect()
        return

    print("\nPlanned removals:")
    for dlg, kind, reason in to_remove:
        print(f" - {build_choice_label(dlg, kind, reason)}")

    if args.dry_run:
        print("\n--dry-run enabled: no changes made.")
        await client.disconnect()
        return

    print("\n⚠️  Proceeding with removal...")
    await leave_or_remove(client, to_remove)

    await client.disconnect()
    print("✅ Done.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nInterrupted.")
