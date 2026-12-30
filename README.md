# Heard the News — first-generation agent

A persistent, rule-based prototype for the “Heard the news?” campaign.

## What it does
- Runs a cycle and stores progress in SQLite.
- Asks the configured opener through a channel adapter.
- If a reply is received, sends the configured book message.
- Pauses when its local daily message budget is exhausted.
- Keeps contact history to avoid repeat outreach.
- Defaults to a safe offline console demo.

## What it does not do yet
This is not a live 24/7 deployment. It does not scrape websites, discover private endpoints, create copies of itself, or send unsolicited messages. To go live, connect an authorized channel that permits this use and host the process on an always-on service.

## Run
Requires Python 3.10+.

```bash
python agent.py
```

No third-party packages are required. The demo prints what it would do and makes no external contact.

## Configure
Edit `config.json`. Paste the verified Amazon listing URL into `amazon_url`. Keep `dry_run` set to `true` until you have installed and tested an authorized channel adapter.

The daily budget is a local message cap, not an OpenAI token quota. ChatGPT subscription limits and API billing are separate.

## Connect a real channel
Implement the `ChannelAdapter` interface in `agent.py` using a platform API or service for which you have authorization and appropriate consent. Respect platform terms, rate limits, opt-outs, and anti-spam rules.

The adapter must provide:
- `find_eligible_contacts(limit)` — return only eligible/opted-in contacts.
- `ask(contact, text)` — send the opener and return a message ID.
- `get_reply(contact, message_id)` — return a reply string or `None`.
- `send_followup(contact, text)` — send the book message.

## Pause and resume
Progress is stored in `agent_state.sqlite3`. When the daily budget is reached, the agent pauses. Increase the budget or wait until the next day to resume. For unattended operation, run it under a process supervisor or scheduled job on a hosted machine.

“Pass it on” is recorded as a possible opt-in handoff. It does not automatically spawn agents or contact third parties.
