#!/usr/bin/env bash
# Extract tunnel URL from journal and save to file
journalctl -u finanzas-tunnel --no-pager -o cat 2>/dev/null | grep -oP 'https://[a-z-]+\.trycloudflare\.com' | head -1 > /home/msotob_/finanzas/.tunnel-url 2>/dev/null
cat /home/msotob_/finanzas/.tunnel-url 2>/dev/null || echo "No URL found"
