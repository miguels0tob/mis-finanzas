#!/usr/bin/env bash
# Cloudflare tunnel wrapper — saves the generated URL to a known file
set -e
URL_FILE="/home/msotob_/finanzas/.tunnel-url"

# Start cloudflared, tee output to capture the URL
/usr/local/bin/cloudflared tunnel --url http://localhost:5500 --no-autoupdate 2>&1 | tee /dev/stderr | while read line; do
  echo "$line"
  # Extract URL from the success message
  if echo "$line" | grep -q "trycloudflare.com"; then
    URL=$(echo "$line" | grep -oP 'https://[a-z-]+\.trycloudflare\.com')
    if [ -n "$URL" ]; then
      echo "$URL" > "$URL_FILE"
      echo "Tunnel URL saved: $URL"
    fi
  fi
done
