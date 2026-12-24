#!/bin/bash
# Puts the dashboard online behind a password, and prints the link.
#   ./share.command            start, or show the link if it is already running
#   ./share.command stop       take it offline
#   ./share.command password   choose a new password
#   ./share.command token      enter a new ngrok authtoken
cd "$(dirname "$0")" || exit 1

SESSION=markets-dashboard
WEB_PORT=3210
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

fail() { echo; echo "$1"; exit 1; }
busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
running() { tmux has-session -t "=$SESSION" 2>/dev/null; }
stop() { tmux kill-session -t "=$SESSION" 2>/dev/null; }
link() {  # ngrok lists its links on this computer only
  curl -s -m 3 http://127.0.0.1:4040/api/tunnels \
    | grep -oE '"public_url": ?"https://[^"]+"' | grep -oE 'https://[^"]+' | head -1
}
ask_token() {
  echo
  echo "Open https://dashboard.ngrok.com/get-started/your-authtoken and press its Copy button."
  echo "(It is a long mix of letters and numbers with a _ in it. An API key will not work.)"
  while true; do
    read -r -s -p "Paste it here, then press Return (nothing will show): " token || exit 1; echo
    # Accept the whole "ngrok config add-authtoken ..." line too, and drop quotes.
    token=$(printf '%s' "$token" | tr -d "\"'\r" | awk '{print $NF}')
    if [[ "$token" =~ ^[A-Za-z0-9]+_[A-Za-z0-9]+$ ]] && [ ${#token} -ge 30 ]; then
      ngrok config add-authtoken "$token" >/dev/null && return
      echo "ngrok could not save that token."
    else
      echo "That does not look like an authtoken (${#token} characters). Copy it again."
    fi
  done
}
show() {
  echo
  echo "Your dashboard:  $1"
  echo "User name: anything. Password: the one you chose."
  echo "To take it offline: ./share.command stop"
}

for tool in tmux ngrok; do
  command -v $tool >/dev/null && continue
  command -v brew >/dev/null || fail "$tool is missing. Install Homebrew from https://brew.sh, then run this again."
  echo "Installing $tool"
  brew install $tool || fail "$tool could not be installed."
done

if [ "$1" = stop ]; then
  if running; then stop; echo "The dashboard is offline."; else echo "It was not running."; fi
  exit 0
fi

if [ "$1" = password ]; then
  rm -f .password
  running && { stop; echo "Taken offline to change the password."; sleep 3; }
fi

if running; then
  url=$(link)
  [ -n "$url" ] && { show "$url"; exit 0; }
  stop; sleep 3
fi
busy $WEB_PORT && fail "The dashboard is already running without a password. Stop it with Control-C in its window, then run this again."

while [ ! -s .password ]; do
  read -r -s -p "Choose a password for the dashboard (12 characters or more): " first || exit 1; echo
  [ ${#first} -ge 12 ] || { echo "That is too short."; continue; }
  read -r -s -p "Type it again: " second || exit 1; echo
  [ "$first" = "$second" ] || { echo "Those did not match."; continue; }
  (umask 077; printf '%s' "$first" > .password)
done

if [ "$1" = token ]; then
  ask_token
elif ! grep -qsE '^ *authtoken: *[^ ]' "$HOME/Library/Application Support/ngrok/ngrok.yml" \
    "$HOME/.config/ngrok/ngrok.yml" && [ -z "$NGROK_AUTHTOKEN" ]; then
  ask_token
fi

echo "Starting. The first time takes a minute or two."
tmux new-session -d -s "$SESSION" "./start.command --password" \; set-option remain-on-exit on \
  || fail "tmux could not start."
for _ in $(seq 150); do
  busy $WEB_PORT && break
  [ "$(tmux display-message -p -t "=$SESSION:" '#{pane_dead}')" = 1 ] && break
  sleep 2
done
if ! busy $WEB_PORT; then
  tmux capture-pane -p -t "=$SESSION:" | grep .
  stop; fail "The dashboard did not start. The reason is above."
fi

# Never go online unless the password is really being asked for.
status=$(curl -s -m 20 -o /dev/null -w '%{http_code}' http://127.0.0.1:$WEB_PORT/)
[ "$status" = 401 ] || { stop; fail "The password check is not working, so nothing was put online."; }

while true; do
  pane=$(tmux split-window -h -P -F '#{pane_id}' -t "=$SESSION:" "ngrok http $WEB_PORT")
  for _ in $(seq 20); do
    url=$(link); [ -n "$url" ] && break 2
    [ "$(tmux display-message -p -t "$pane" '#{pane_dead}')" = 1 ] && break
    sleep 1
  done
  reason=$(tmux capture-pane -p -J -S - -t "$pane" | grep .)
  tmux kill-pane -t "$pane"
  # These codes mean the token is missing, malformed, wrong or revoked.
  if [[ "$reason" =~ ERR_NGROK_(105|107|4018)([^0-9]|$) ]]; then
    echo "ngrok did not accept the saved authtoken."
    ask_token
  else
    echo "$reason"
    stop; fail "ngrok did not start. The reason is above."
  fi
done
show "$url"
echo "You can close this window. Your computer must stay on and awake."
