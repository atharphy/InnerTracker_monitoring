#!/usr/bin/env bash
# Sourced by every script in bin/ and components/. Not meant to be run
# directly.

stack_root() {
  # Walk up from this file's directory to the repo root (the directory that
  # contains config/).
  local dir
  dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  echo "${dir}"
}

STACK_ROOT="$(stack_root)"
export STACK_ROOT

PATHS_FILE="${PATHS_FILE:-${STACK_ROOT}/config/paths.conf}"

if [[ ! -f "${PATHS_FILE}" ]]; then
  echo "ERROR: ${PATHS_FILE} not found." >&2
  echo "Copy config/paths.conf.example to config/paths.conf and fill it in first." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "${PATHS_FILE}"
set +a

# paths.conf must never override this - re-assert it after sourcing.
STACK_ROOT="$(stack_root)"
export STACK_ROOT

require_var() {
  local name="$1"
  if [[ -z "${!name:-}" ]]; then
    echo "ERROR: ${name} is not set in ${PATHS_FILE}." >&2
    exit 1
  fi
}

wait_for_pid_exit() {
  local pid="$1" tries="${2:-40}"
  for _ in $(seq 1 "${tries}"); do
    kill -0 "${pid}" 2>/dev/null || return 0
    sleep 0.25
  done
  return 1
}

stop_pidfile() {
  # stop_pidfile <pid_file> <fallback-pgrep-pattern> <label>
  local pid_file="$1" pattern="$2" label="$3" stopped=0

  if [[ -f "${pid_file}" ]]; then
    local pid
    pid="$(cat "${pid_file}")"
    if [[ "${pid}" =~ ^[0-9]+$ ]] && kill -0 "${pid}" 2>/dev/null; then
      kill -TERM "${pid}"
      wait_for_pid_exit "${pid}" 40 || kill -KILL "${pid}" 2>/dev/null || true
      stopped=1
    fi
    rm -f "${pid_file}"
  fi

  if [[ -n "${pattern}" ]]; then
    local pids
    pids="$(pgrep -f -- "${pattern}" || true)"
    if [[ -n "${pids}" ]]; then
      stopped=1
      kill -TERM ${pids} 2>/dev/null || true
      sleep 1
      pids="$(pgrep -f -- "${pattern}" || true)"
      [[ -n "${pids}" ]] && kill -KILL ${pids} 2>/dev/null || true
    fi
  fi

  if [[ "${stopped}" -eq 1 ]]; then
    echo "${label} stopped."
  else
    echo "${label} was not running."
  fi
}

status_pidfile() {
  # status_pidfile <pid_file> <label>
  local pid_file="$1" label="$2"
  if [[ -f "${pid_file}" ]]; then
    local pid
    pid="$(cat "${pid_file}")"
    if [[ "${pid}" =~ ^[0-9]+$ ]] && kill -0 "${pid}" 2>/dev/null; then
      printf '%-22s running (pid %s)\n' "${label}" "${pid}"
      return 0
    fi
  fi
  printf '%-22s stopped\n' "${label}"
  return 1
}
