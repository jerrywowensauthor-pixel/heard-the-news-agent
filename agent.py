#!/usr/bin/env python3
"""Heard the News — safe, persistent first-generation prototype."""
import json
import sqlite3
import time
from datetime import date
from pathlib import Path
from typing import Optional, Protocol, Iterable
from dataclasses import dataclass


@dataclass
class Contact:
    contact_id: str
    display_name: str = "contact"


class ChannelAdapter(Protocol):
    """Implement only for an authorized, opt-in channel."""
    def find_eligible_contacts(self, limit: int) -> Iterable[Contact]: ...
    def ask(self, contact: Contact, text: str) -> str: ...
    def get_reply(self, contact: Contact, message_id: str) -> Optional[str]: ...
    def send_followup(self, contact: Contact, text: str) -> None: ...


class ConsoleAdapter:
    """Offline demo. It never contacts a real person or service."""
    def find_eligible_contacts(self, limit: int):
        return [Contact("demo-001", "Demo contact")][:limit]

    def ask(self, contact: Contact, text: str) -> str:
        print(f"AGENT -> {contact.display_name}: {text}")
        return "demo-message-001"

    def get_reply(self, contact: Contact, message_id: str) -> Optional[str]:
        return "Yes, what's the news?"

    def send_followup(self, contact: Contact, text: str) -> None:
        print(f"AGENT -> {contact.display_name}: {text}")


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS contacts (
            contact_id TEXT PRIMARY KEY, status TEXT NOT NULL, last_seen TEXT NOT NULL)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
            contact_id TEXT, event TEXT NOT NULL, detail TEXT)""")
        self.db.commit()

    def seen(self, contact_id: str) -> bool:
        return self.db.execute(
            "SELECT 1 FROM contacts WHERE contact_id=?", (contact_id,)
        ).fetchone() is not None

    def mark(self, contact_id: str, status: str):
        self.db.execute(
            "INSERT INTO contacts VALUES(?,?,?) ON CONFLICT(contact_id) DO UPDATE SET "
            "status=excluded.status,last_seen=excluded.last_seen",
            (contact_id, status, date.today().isoformat()))
        self.db.commit()

    def log(self, contact_id: str, event: str, detail: str = ""):
        self.db.execute(
            "INSERT INTO events(created_at,contact_id,event,detail) VALUES(?,?,?,?)",
            (time.strftime("%Y-%m-%dT%H:%M:%S"), contact_id, event, detail))
        self.db.commit()

    def sent_today(self) -> int:
        row = self.db.execute(
            "SELECT COUNT(*) FROM events WHERE event IN ('opener_sent','book_message_sent') "
            "AND substr(created_at,1,10)=?", (date.today().isoformat(),)).fetchone()
        return int(row[0])


def load_config():
    return json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8"))


def run_once(adapter: ChannelAdapter, cfg: dict, store: Store):
    budget = int(cfg["daily_message_budget"])
    if store.sent_today() >= budget:
        print(f"PAUSED: daily message budget reached ({store.sent_today()}/{budget}).")
        return

    processed = 0
    for contact in adapter.find_eligible_contacts(int(cfg["max_contacts_per_cycle"])):
        if processed >= int(cfg["max_contacts_per_cycle"]):
            break
        if store.seen(contact.contact_id):
            continue
        if store.sent_today() >= budget:
            print("PAUSED: budget reached; progress is saved.")
            break

        if cfg.get("dry_run", True):
            print(f"DRY RUN: would ask {contact.display_name}: {cfg['opener']}")
            store.mark(contact.contact_id, "dry_run")
            store.log(contact.contact_id, "dry_run", "No external message sent")
            processed += 1
            continue

        message_id = adapter.ask(contact, cfg["opener"])
        store.log(contact.contact_id, "opener_sent", message_id)
        reply = adapter.get_reply(contact, message_id)

        if reply is None or not reply.strip():
            store.mark(contact.contact_id, "no_reply")
            store.log(contact.contact_id, "no_reply")
        elif reply.strip().lower() in {"stop", "unsubscribe", "do not contact", "remove me"}:
            store.mark(contact.contact_id, "opted_out")
            store.log(contact.contact_id, "opt_out", reply)
        else:
            message = cfg["book_message"].format(
                book_title=cfg["book_title"], amazon_url=cfg["amazon_url"])
            adapter.send_followup(contact, message)
            store.log(contact.contact_id, "book_message_sent", "Reply received")
            store.mark(contact.contact_id, "message_delivered")
            store.log(contact.contact_id, "handoff_available",
                      "Offer an explicit opt-in referral; no automatic agent spawning.")
        processed += 1

    print(f"Cycle complete. Processed {processed} eligible contact(s).")


def main():
    cfg = load_config()
    store = Store(cfg["database"])
    adapter = ConsoleAdapter()  # Replace only with an authorized channel adapter.
    print(f"{cfg['campaign_name']} — {'DRY RUN' if cfg.get('dry_run', True) else 'LIVE'}")
    run_once(adapter, cfg, store)


if __name__ == "__main__":
    main()
