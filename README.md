# Agents

A lightweight Python market-checking agent that reviews recent price action and produces educational investment suggestions for a watchlist, including a concise "top 3 trades today" text message.

## What It Does

The agent can:

1. Look at the market over the last trading day or the last trading week.
2. Compare a list of tickers against a benchmark such as `SPY`.
3. Score each ticker using simple signals:
   - recent return
   - return relative to the benchmark
   - short-term trend
   - short-term volatility penalty
4. Print a plain-English suggestion report with a bullish, neutral, or avoid signal.

This is a research helper, not personalized financial advice.

## Files

- `market_agent.py`: CLI agent
- `daily_email_report.py`: runs the agent and emails the report through SMTP
- `daily_sms_report.py`: runs the agent and sends the top trade ideas by SMS through Twilio
- `run_daily_report.sh`: local runner script for unattended execution
- `run_daily_text_report.sh`: local runner script for the SMS workflow
- `launchd/com.patrickdepape.market-agent.plist`: macOS scheduler template

## Data Sources

The agent supports two ways to get market data:

1. `yfinance` if you install it and have network access
2. local CSV files if you want a no-network workflow

For CSV mode, add one file per ticker in a folder, for example:

```text
data/
  AAPL.csv
  MSFT.csv
  NVDA.csv
  SPY.csv
```

Each CSV should contain at least:

```csv
Date,Close
2026-04-10,185.12
2026-04-13,187.43
```

`Adj Close` is also supported and will be preferred when present.

## Usage

Run with local CSV files:

```bash
python3 market_agent.py \
  --tickers AAPL MSFT NVDA \
  --benchmark SPY \
  --lookback week \
  --csv-dir data
```

Run with `yfinance`:

```bash
python3 market_agent.py \
  --tickers AAPL MSFT NVDA \
  --benchmark SPY \
  --lookback day \
  --use-yfinance
```

## Optional Dependency

If you want live downloads through Yahoo Finance:

```bash
pip install yfinance
```

## Daily Email Setup

This repo includes a simple daily email flow:

1. `daily_email_report.py` runs `market_agent.py`
2. it sends the output through SMTP
3. `launchd` runs it automatically on your Mac

### 1. Edit the runner script

Open [run_daily_report.sh](/Users/patrickdepape/Documents/GitHub/Agents/run_daily_report.sh) and set:

- your SMTP provider values
- your email address
- your app password
- the tickers you want to track
- whether you want `--lookback day` or `--lookback week`
- whether you want `--csv-dir data` or `--use-yfinance`

For Gmail, use:

- `SMTP_HOST=smtp.gmail.com`
- `SMTP_PORT=587`
- an App Password, not your normal Gmail password

### 2. Test it manually

```bash
chmod +x run_daily_report.sh
./run_daily_report.sh
```

If successful, the script will:

- email the report to `TO_EMAIL`
- save a local copy to `reports/latest-report.txt`

### 3. Schedule it with `launchd`

Copy the template plist into your LaunchAgents folder:

```bash
mkdir -p ~/Library/LaunchAgents
cp launchd/com.patrickdepape.market-agent.plist ~/Library/LaunchAgents/
```

Then load it:

```bash
launchctl load ~/Library/LaunchAgents/com.patrickdepape.market-agent.plist
```

To run it immediately once:

```bash
launchctl start com.patrickdepape.market-agent
```

To unload it later:

```bash
launchctl unload ~/Library/LaunchAgents/com.patrickdepape.market-agent.plist
```

### 4. Change the schedule

Edit [launchd/com.patrickdepape.market-agent.plist](/Users/patrickdepape/Documents/GitHub/Agents/launchd/com.patrickdepape.market-agent.plist).

The current template is set to run Monday through Friday at `16:30`.

Each weekday has its own `StartCalendarInterval` entry, so you can change the time once across all of them or remove days you do not want.

### Cron Alternative

If you prefer cron, run:

```bash
crontab -e
```

Then add:

```cron
30 16 * * 1-5 /Users/patrickdepape/Documents/GitHub/Agents/run_daily_report.sh
```

This runs Monday through Friday at 4:30 PM local time.

## Output

The report includes:

- benchmark performance for the selected window
- each ticker's recent return
- relative strength versus the benchmark
- a composite score
- a suggestion label and short rationale

## Notes

- `day` compares the latest close with the prior trading close.
- `week` compares the latest close with the close five trading bars earlier.
- The scoring model is intentionally simple so it is easy to inspect and change.
- No backtesting, portfolio sizing, tax logic, or brokerage integration is included yet.

## Good Next Steps

1. Add sector diversification rules.
2. Add position sizing based on a risk budget.
3. Save reports to JSON or Markdown.
4. Add backtests before using the signals seriously.
5. Move SMTP secrets out of the script and into your shell profile or macOS Keychain.

## Daily SMS Setup

If you want the agent to text you the top 3 ideas for the day, use the Twilio-based SMS flow.

### 1. Create a Twilio phone number

You will need:

- a `TWILIO_ACCOUNT_SID`
- a `TWILIO_AUTH_TOKEN`
- a Twilio phone number for `TWILIO_FROM_NUMBER`
- your personal number as `TO_PHONE_NUMBER`

### 2. Edit the SMS runner

Open [run_daily_text_report.sh](/Users/patrickdepape/Documents/GitHub/Agents/run_daily_text_report.sh) and set:

- your Twilio credentials
- your destination phone number
- the tickers you want to rank each day
- whether you want `--csv-dir data` or `--use-yfinance`

The default script sends the top 3 symbols from `AAPL`, `MSFT`, and `NVDA` compared with `SPY`.

### 3. Test the message without sending it

```bash
python3 daily_sms_report.py \
  --tickers AAPL MSFT NVDA \
  --benchmark SPY \
  --lookback day \
  --csv-dir data \
  --top-n 3 \
  --dry-run
```

### 4. Send a real message manually

```bash
chmod +x run_daily_text_report.sh
./run_daily_text_report.sh
```

If successful, the script will:

- send an SMS to `TO_PHONE_NUMBER`
- save a local copy to `reports/latest-sms.txt`

### 5. Schedule it

You can duplicate the existing launchd plist and point it at [run_daily_text_report.sh](/Users/patrickdepape/Documents/GitHub/Agents/run_daily_text_report.sh), or update the existing plist if you want text messages instead of email.

For example, change the `ProgramArguments` entry to:

```xml
<array>
  <string>/bin/zsh</string>
  <string>/Users/patrickdepape/Documents/GitHub/Agents/run_daily_text_report.sh</string>
</array>
```

### SMS Output

The text message is intentionally short and includes:

- the top ranked trade ideas for the selected day or week
- a `BUY`, `WATCH`, or `AVOID` label for each symbol
- each symbol's score, return, and relative strength

Example:

```text
Top 3 trades for 2026-04-19
Window: day | SPY: +0.42%
1. NVDA BUY score 4.3 ret +1.10% rel +0.68%
2. MSFT WATCH score 1.2 ret +0.30% rel -0.12%
3. AAPL AVOID score -0.5 ret -0.20% rel -0.62%
Research only, not personalized financial advice.
```
