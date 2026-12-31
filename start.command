#!/bin/bash
# Starts the dashboard and opens it. Run ./start.command, or double-click it on a Mac.
#   --phone   also let phones on the same Wi-Fi open it (home networks only)
#   --live    like --phone, and installs new versions from GitHub as they arrive
#   --key     save your free keys and email, which turn on stocks, filings and earnings dates
cd "$(dirname "$0")" || exit 1

if [ "$1" = "--key" ]; then
  saved() { sed -n "s/^$1=//p" backend/.env 2>/dev/null | tail -1; }
  bad() { echo "$1 Nothing was saved."; exit 1; }
  echo "Press Enter at any question to keep what is already saved, or to skip it."
  echo
  echo "1. Share prices. Copy your key from https://www.tiingo.com/account/api/token"
  read -rsp "   Paste it here (nothing will show): " tiingo; echo
  tiingo=${tiingo:-$(saved TIINGO_API_KEY)}
  [ -z "$tiingo" ] || [[ "$tiingo" =~ ^[A-Za-z0-9]{20,}$ ]] || bad "That does not look like a Tiingo key."
  echo
  echo "2. Filings and earnings reports. The SEC needs a contact email, which is sent only to them."
  read -rp "   Your email: " email
  email=${email:-$(saved SEC_CONTACT)}
  [ -z "$email" ] || [[ "$email" =~ ^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$ ]] \
    || bad "That does not look like an email address."
  echo
  echo "3. Upcoming earnings dates. Get a free key from https://www.alphavantage.co/support/#api-key"
  read -rsp "   Paste it here (nothing will show): " alpha; echo
  alpha=${alpha:-$(saved ALPHA_VANTAGE_API_KEY)}
  [ -z "$alpha" ] || [[ "$alpha" =~ ^[A-Za-z0-9]{8,}$ ]] || bad "That does not look like an Alpha Vantage key."
  echo
  echo "4. Gold, silver and oil futures. Get a free key from https://api-ninjas.com"
  read -rsp "   Paste it here (nothing will show): " ninjas; echo
  ninjas=${ninjas:-$(saved API_NINJAS_KEY)}
  [ -z "$ninjas" ] || [[ "$ninjas" =~ ^[A-Za-z0-9+/=_-]{16,}$ ]] || bad "That does not look like an API Ninjas key."
  echo
  echo "5. Ask Claude, the chat on every page. Create a key at https://platform.claude.com/settings/keys"
  echo "   Unlike the others, Anthropic charges for each question, usually a few US cents."
  read -rsp "   Paste it here (nothing will show): " claude; echo
  claude=${claude:-$(saved ANTHROPIC_API_KEY)}
  [ -z "$claude" ] || [[ "$claude" =~ ^sk-ant-[A-Za-z0-9_-]{20,}$ ]] || bad "That does not look like a Claude API key."
  echo
  echo "6. Your portfolio. In Trading 212, switch to Practice, then make a key under Settings, API."
  echo "   Allow account data, portfolio, order history and metadata. To trade, allow orders too."
  read -rsp "   Paste the key here (nothing will show): " t212; echo
  read -rsp "   Paste the secret here (nothing will show): " t212s; echo
  t212=${t212:-$(saved T212_API_KEY)}; t212s=${t212s:-$(saved T212_API_SECRET)}
  [[ "$t212$t212s" =~ [[:space:]] ]] && bad "That does not look like a Trading 212 key."
  { [ -z "$t212" ] && [ -z "$t212s" ]; } || { [ -n "$t212" ] && [ -n "$t212s" ]; } \
    || bad "Trading 212 needs both the key and the secret."
  umask 077
  { grep -vE '^(TIINGO_API_KEY|SEC_CONTACT|ALPHA_VANTAGE_API_KEY|API_NINJAS_KEY|ANTHROPIC_API_KEY|T212_API_KEY|T212_API_SECRET)=' backend/.env 2>/dev/null
    echo "TIINGO_API_KEY=$tiingo"; echo "SEC_CONTACT=$email"; echo "ALPHA_VANTAGE_API_KEY=$alpha"
    echo "API_NINJAS_KEY=$ninjas"; echo "ANTHROPIC_API_KEY=$claude"
    echo "T212_API_KEY=$t212"; echo "T212_API_SECRET=$t212s"
  } >backend/.env.new && mv backend/.env.new backend/.env \
    || { echo "The answers could not be saved."; exit 1; }
  echo; echo "Saved. If the dashboard is running, stop it and start it again."
  exit 0
fi

API_PORT=8210
WEB_PORT=3210
HOST=127.0.0.1
[ "$1" = "--phone" ] || [ "$1" = "--live" ] && HOST=0.0.0.0
if [ "$1" = "--password" ]; then  # used by share.command
  DASHBOARD_PASSWORD=$(cat .password 2>/dev/null)
  [ -n "$DASHBOARD_PASSWORD" ] || { echo "No password is saved. Run ./share.command instead."; exit 1; }
  export DASHBOARD_PASSWORD
fi

fail() { echo; echo "$1"; exit 1; }
busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

# Double-clicking skips the shell settings that put these on the path.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v node >/dev/null && [ -s "$HOME/.nvm/nvm.sh" ]; then . "$HOME/.nvm/nvm.sh"; fi

command -v node >/dev/null || fail "Node.js is missing. Install version 22 from https://nodejs.org, then run this again."
node -e 'process.exit(+process.versions.node.split(".")[0] >= 22 ? 0 : 1)' \
  || fail "Node.js $(node -v) is too old. Install version 22 or later, then run this again."
for port in $API_PORT $WEB_PORT; do
  busy "$port" && fail "Port $port is already in use. The dashboard may already be running: http://localhost:$WEB_PORT"
done

echo "1/3  Setting up Python"
if [ ! -x backend/.venv/bin/uvicorn ] || [ backend/requirements.txt -nt backend/.venv/bin/uvicorn ]; then
  python=""
  for candidate in python3.13 python3.12 python3.11 python3.14 python3; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
      python="$candidate"; break
    fi
  done
  if [ -n "$python" ]; then
    "$python" -m venv --clear backend/.venv \
      && backend/.venv/bin/python -m pip install -q --disable-pip-version-check -r backend/requirements.txt \
      || fail "Python packages could not be installed."
  elif command -v uv >/dev/null; then
    uv venv -q --clear --python 3.13 backend/.venv \
      && uv pip install -q -p backend/.venv -r backend/requirements.txt \
      || fail "Python packages could not be installed."
  else
    fail "Python 3.11 or later is missing. Install it from https://www.python.org/downloads, then run this again."
  fi
fi

echo "2/3  Building the page"
export NEXT_TELEMETRY_DISABLED=1 API_URL="http://127.0.0.1:$API_PORT"
(cd frontend && npm ci --no-audit --no-fund --loglevel=error && npm run build >build.log 2>&1) \
  || fail "The page could not be built. Details may be in frontend/build.log."

echo "3/3  Starting"
end_servers() {
  kill $api $web 2>/dev/null
  for _ in $(seq 20); do kill -0 $api 2>/dev/null || kill -0 $web 2>/dev/null || break; sleep 0.5; done
  kill -9 $api $web 2>/dev/null  # a request that never ends must not block a restart
  wait $api $web 2>/dev/null
}
stop() { trap - EXIT INT TERM HUP; end_servers; echo "Stopped."; exit 0; }
trap stop EXIT INT TERM HUP
(cd backend && exec .venv/bin/uvicorn app.main:app --port $API_PORT --log-level warning) & api=$!
(cd frontend && exec node node_modules/next/dist/bin/next start -H $HOST -p $WEB_PORT >/dev/null) & web=$!
for _ in $(seq 60); do busy $API_PORT && busy $WEB_PORT && break; sleep 0.5; done
busy $API_PORT && busy $WEB_PORT || fail "The servers did not start."

echo
echo "On this computer:  http://localhost:$WEB_PORT"
if [ "$HOST" = 0.0.0.0 ]; then
  address=$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || hostname -I 2>/dev/null | cut -d' ' -f1)
  echo "Phone or tablet:   http://${address:-this-computer}:$WEB_PORT  (same Wi-Fi)"
fi
echo "Keep this window open. Press Control-C to stop."
[ -z "$DASHBOARD_PASSWORD$UPDATED" ] && command -v open >/dev/null && open "http://localhost:$WEB_PORT"

[ "$1" = "--live" ] && echo "Checking GitHub for new versions every 10 seconds."

# The whole loop is read before it runs, so an update may safely replace this file.
seconds=0
while kill -0 $api 2>/dev/null && kill -0 $web 2>/dev/null; do
  sleep 2
  seconds=$((seconds + 2))
  if [ "$1" = "--live" ] && [ $((seconds % 10)) = 0 ]; then
    before=$(git rev-parse HEAD)
    git pull -q --ff-only >/dev/null 2>&1
    if [ "$(git rev-parse HEAD)" != "$before" ]; then
      echo; echo "$(date +%H:%M)  New version: $(git log -1 --format=%s)"
      trap - EXIT INT TERM HUP
      end_servers
      UPDATED=1 exec ./start.command --live
    fi
  fi
done
echo "One of the servers stopped unexpectedly."
