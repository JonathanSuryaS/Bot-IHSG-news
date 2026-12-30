---
name: list
description: Manage the user's own saved lists of IDX stocks, used by /portfolio <list name>. Commands are /list, /list show NAMA, /list create NAMA KODE KODE ..., /list add NAMA KODE, /list remove NAMA KODE, /list delete NAMA. Not the watchlist (that is /watch).
---

# /list: manage saved lists of stocks

This is a thin wrapper around a command. Don't add analysis or commentary.

Run it like this (the launcher finds the repo by itself):
`~/.local/bin/ihsg brief-list <args>`

## Procedure

1. Pass everything the user typed after `/list` as the arguments, unchanged:
   - `/list` → no arguments
   - `/list bank` → `bank`
   - `/list create bank BBCA BBRI BMRI` → `create bank BBCA BBRI BMRI`
   - `/list add bank BBNI`, `/list remove bank BMRI`, `/list delete bank` → the same way
2. Run the command once per message. Don't correct names or codes, don't turn a
   company name into a code, and don't retry with something else when the command
   refuses: its message says what to do.
3. Only run `delete` when the user typed the word `delete` themselves.
4. Reply with the command's output, unchanged. No preamble, no extra advice.
