# Status — 25 Nov 2026

Short version. Details: [bot-build-log.md](bot-build-log.md), [plan.md](plan.md) (direction), [hermes-basics.md](hermes-basics.md).

## What works

| Feature | How you use it | Model |
|---|---|---|
| Morning brief | arrives by itself, weekdays 07:30 WIB (cron `ihsg-morning`, script, no agent loop); `/ihsg-brief` sends it now | deepseek-v4.1-flash-1017 via `config/llm.yaml` |
| Closing report | arrives by itself, weekdays 16:45 WIB (cron `ihsg-closing`, no agent loop) | deepseek-v4.1-flash-1017 via `config/llm.yaml` |
| Price alerts | arrive by themselves every 15 min in market hours, only when something moves | none (free) |
| Stock analysis (+ chart image & 🕯 Teknikal section) | `/analysis weekly BBCA` · `/analysis monthly TLKM` | deepseek-v4.1-flash-1017 |
| Fundamentals | `/fundamental BBRI` (4 years of statements + trends) | none (Python) |
| Valuation | `/valuasi BBRI` (DCF/DDM, sensitivity, Excel file; assumptions in `config/valuation.yaml`) | none (Python) |
| Chart | `/chart BBRI` · `/chart IHSG weekly` (image + MA/RSI/MACD/support/resistance/candle pattern) | none for the numbers (Python); chat model only starts it |
| Dividends | `/dividen BBRI` · `/dividen BBRI 3800` (with your buy price) | none for the numbers (Python); chat model only relays |
| Learn ratios | `/formula` · `/formula ROE` · `/formula ROE BBRI` (text in `config/formulas.yaml`) | none for the content (Python); chat model only relays |
| Portfolio risk | `/portfolio` (watchlist) · `/portfolio BBCA BBRI ADRO` · `/portfolio bank` (a saved list) | none for the numbers (Python); chat model only relays |
| Saved lists | `/list` · `/list create bank BBCA BBRI BMRI` · `/list add` / `remove` / `delete` (same lists as `quant-list`) | none for the content (Python); chat model only relays |
| Watchlist | `/watch list` · `/watch add BMRI` · `/watch remove ASII` | deepseek-v4.1-flash-1017 |
| Alert settings | `/alert show` · `/alert set TLKM move 2` · `/alert off ASII` | deepseek-v4.1-flash-1017 |
| Command list | `/menu` (text in `config/menu.txt`) | none (quick command, 0 tokens) |

To change a model:
- chat (`/watch`, `/alert`, ...): `hermes config set model.default <model>` then `hermes gateway restart`
- morning brief: `hermes cron edit ihsg-morning --model <model>`
- analysis: edit `config/llm.yaml` → `models.analysis`

## Try first (in this order)

1. On Telegram: `/watch list` and `/alert show` (quick, free)
2. On Telegram: `/analysis weekly BBCA` (report arrives in ~30 seconds)
3. Tomorrow 07:30: check the morning brief arrives, with the new 🌏 global section
4. Tomorrow during market hours: see if alerts are too many or too few, then adjust with `/alert set`

## Before tomorrow morning

- [ ] Commit the new work (see below)
- [ ] Keep the Mac awake: `sudo pmset repeat wakeorpoweron MTWRF 07:20:00`, plugged in
- [ ] Gateway must be running (after a reboot: `hermes gateway`)

## Next (pick later, one at a time)

1. ~~Closing report~~ done: `ihsg-closing` 16:45
2. Read briefs for a week and tune the prompts
3. Move to a VPS so the Mac can be off
4. Later: RAG over annual reports, web app

## If something breaks

The bot warns you itself: `ihsg-health-morning` (08:15) and `ihsg-health-evening`
(18:30) send "⚠️ Cek sistem" when the brief, closing report or alerts didn't go out.
After moving the repo, run `./scripts/install.sh` again.


- Bot silent: `hermes gateway status`, then `tail -30 ~/.hermes/logs/gateway.log`
- "No fresh data today": run `uv run brief-check-day` and `uv run brief-fetch` in the repo
- Analysis failed: `tail -20 data/report.log`
- Alerts: `tail -20 ~/.hermes/logs/ihsg-alerts.log`
