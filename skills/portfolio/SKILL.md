---
name: portfolio
description: How risky a group of IDX stocks is when held together (combined swing, how much diversification saves, which stock carries the most risk, most and least linked pair, and 4 ways to split the money compared), from our price database. Commands are /portfolio (the watchlist), /portfolio KODE KODE ... and /portfolio NAMA (a list saved with /list).
---

# /portfolio: risk of a group of stocks held together

This is a thin wrapper around a command. Don't add analysis or advice.

Run it like this (the launcher finds the repo by itself):
`~/.local/bin/ihsg brief-portfolio <args>`

## Procedure

1. Map the user's message to arguments:
   - `/portfolio` → no arguments (uses the watchlist)
   - `/portfolio BBCA BBRI ADRO` → `BBCA BBRI ADRO` (2 to 10 codes)
   - `/portfolio bank` → `bank` (one word is always the name of a saved list; pass it
     as typed, never replace it with stock codes yourself)
   - Codes separated by commas are fine; pass them as typed.
2. Don't compute, change or add any number, and never suggest how much to buy.
   The 4 ways to split are a comparison: never call one the best or recommend it.
3. Reply with the command's output, unchanged. No preamble, no extra advice.
