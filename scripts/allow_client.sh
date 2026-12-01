#!/usr/bin/env bash
# Allow one machine to reach one port on this VM. Run ON the central
# instance (as root) - never on the sending machine.
#
# Usage: allow_client.sh <source-ip> <port> [label]
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
  echo "Usage: $0 <source-ip> <port> [label]" >&2
  exit 1
fi

IP="$1"
PORT="$2"
LABEL="${3:-}"

if [[ "$IP" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
  FAMILY="ipv4"
elif [[ "$IP" =~ : ]]; then
  FAMILY="ipv6"
else
  echo "ERROR: '$IP' does not look like an IPv4 or IPv6 address." >&2
  exit 1
fi

if firewall-cmd --list-rich-rules | grep -qF "source address=\"${IP}\" port port=\"${PORT}\""; then
  echo "Rule for ${IP} on port ${PORT} already exists. Nothing to do."
  exit 0
fi

firewall-cmd --permanent --add-rich-rule="rule family=\"${FAMILY}\" source address=\"${IP}\" port port=\"${PORT}\" protocol=\"tcp\" accept"
firewall-cmd --reload

echo "Added: ${IP} (${FAMILY}) -> port ${PORT}${LABEL:+ ($LABEL)}"
echo
echo "Current allowlist for port ${PORT}:"
firewall-cmd --list-rich-rules | grep "port=\"${PORT}\"" || echo "  (none)"
