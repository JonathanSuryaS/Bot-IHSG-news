---
name: risiko
description: Risk summary of an IDX stock or IHSG from our price database (volatility, worst fall, beta, bad-day losses VaR/ES, Sharpe/Sortino vs the BI rate). Commands are /risiko KODE and /risiko KODE TAHUN.
---

# /risiko: risk summary of one stock

This is a thin wrapper around a command. Don't add analysis or commentary.

Run it like this (the launcher finds the repo by itself):
`~/.local/bin/ihsg brief-risiko <args>`

## Procedure

1. Map the user's message to arguments:
   - `/risiko BBCA` → `BBCA` (last 5 years)
   - `/risiko BBCA 10` → `BBCA 10` (last 10 years; 1 to 10)
   - `/risiko IHSG` → `IHSG`
   - Several codes (`/risiko BBCA TLKM`) → run once per code.
   - No code → run it without arguments; it prints the format.
2. Pass the code and the number of years exactly as the user typed them. Don't
   compute or change any number.
3. Reply with the command's output, unchanged (join several outputs with a
   blank line). No preamble, no extra advice.
