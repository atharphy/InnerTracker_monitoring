#!/usr/bin/env bash
# Trust one machine's SSH public key for passwordless access to the
# cabling DB export tooling on this machine. Run HERE (as root, on the
# machine that hosts the cabling DB), not on the machine requesting access.
#
# Usage: allow_ssh_key.sh "<public key string>" [label]
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "Usage: $0 \"<public key string>\" [label]" >&2
  exit 1
fi

KEY="$1"
LABEL="${2:-}"

if [[ ! "${KEY}" =~ ^(ssh-ed25519|ssh-rsa|ecdsa-sha2-) ]]; then
  echo "ERROR: that doesn't look like a public key (expected it to start with" >&2
  echo "ssh-ed25519, ssh-rsa or ecdsa-sha2-...). Paste the whole line from the" >&2
  echo "*.pub file, not the private key." >&2
  exit 1
fi

AUTH_KEYS="${HOME}/.ssh/authorized_keys"
mkdir -p "$(dirname "${AUTH_KEYS}")"
touch "${AUTH_KEYS}"
chmod 700 "$(dirname "${AUTH_KEYS}")"
chmod 600 "${AUTH_KEYS}"

# Compare on the key material itself (fields 1-2), not any trailing
# comment, so the same key submitted with a different label still counts
# as already-trusted instead of being added twice.
KEY_BODY="$(awk '{print $1, $2}' <<< "${KEY}")"
if grep -qF "${KEY_BODY}" "${AUTH_KEYS}"; then
  echo "This key is already trusted. Nothing to do."
  exit 0
fi

echo "${KEY}${LABEL:+ ${LABEL}}" >> "${AUTH_KEYS}"
echo "Trusted a new key${LABEL:+ (${LABEL})}."
echo
echo "Current authorized_keys entries:"
nl -ba "${AUTH_KEYS}"
