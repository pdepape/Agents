#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPYCACHEPREFIX="${PYTHONPYCACHEPREFIX:-/tmp/agents-pycache}"

# Fill these in before scheduling.
export TWILIO_ACCOUNT_SID="${TWILIO_ACCOUNT_SID:-your_twilio_account_sid}"
export TWILIO_AUTH_TOKEN="${TWILIO_AUTH_TOKEN:-your_twilio_auth_token}"
export TWILIO_FROM_NUMBER="${TWILIO_FROM_NUMBER:-+15555550123}"
export TO_PHONE_NUMBER="${TO_PHONE_NUMBER:-+15555550123}"

python3 "$SCRIPT_DIR/daily_sms_report.py" \
  --tickers AAPL MSFT NVDA \
  --benchmark SPY \
  --lookback day \
  --csv-dir "$SCRIPT_DIR/data" \
  --top-n 3 \
  --save-report "$SCRIPT_DIR/reports/latest-sms.txt"
