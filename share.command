#!/bin/bash
# Puts the dashboard online behind a password, and prints the link.
#   ./share.command            start, or show the link if it is already running
#   ./share.command stop       take it offline
#   ./share.command password   choose a new password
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

if ! grep -qsE '^ *authtoken: *[^ ]' "$HOME/Library/Application Support/ngrok/ngrok.yml" \
    "$HOME/.config/ngrok/ngrok.yml" && [ -z "$NGROK_AUTHTOKEN" ]; then
  echo "Copy your authtoken from https://dashboard.ngrok.com/get-started/your-authtoken"
  read -r -s -p "Paste it here: " token || exit 1; echo
  ngrok config add-authtoken "$token" >/dev/null || fail "ngrok did not accept that token."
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

tmux split-window -h -t "=$SESSION:" "ngrok http $WEB_PORT"
for _ in $(seq 20); do url=$(link); [ -n "$url" ] && break; sleep 1; done
if [ -z "$url" ]; then
  tmux capture-pane -p -t "=$SESSION:" | grep .
  stop; fail "ngrok did not start. The reason is above."
fi
show "$url"
echo "You can close this window. Your computer must stay on and awake."
