#!/usr/bin/env bash
#
# Finance Monitor — start / stop / restart / status
#
# Usage:
#   ./start.sh              Start in foreground (Ctrl-C to stop)
#   ./start.sh -d           Start as daemon (background)
#   ./start.sh stop         Stop running daemon
#   ./start.sh restart      Restart daemon
#   ./start.sh status       Show running status
#   ./start.sh logs         Tail daemon log output
#   ./start.sh logs -f      Follow daemon logs (like tail -f)
#
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
PID_DIR="$ROOT_DIR/.pids"
LOG_DIR="$ROOT_DIR/logs"
BACKEND_PID_FILE="$PID_DIR/backend.pid"
FRONTEND_PID_FILE="$PID_DIR/frontend.pid"
BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; NC='\033[0m'

# ─── Helpers ────────────────────────────────────────────────────────

banner() {
  echo ""
  echo -e "${CYAN}╔══════════════════════════════════════╗${NC}"
  echo -e "${CYAN}║${BOLD}       Finance Monitor v1.0           ${NC}${CYAN}║${NC}"
  echo -e "${CYAN}╚══════════════════════════════════════╝${NC}"
  echo ""
}

# ─── Portable env ───────────────────────────────────────────────────
# Shared hosts often have a tiny /dev/shm; use a temp dir under the project.

export PIP_CACHE_DIR="${PIP_CACHE_DIR:-$ROOT_DIR/.cache/pip}"
export TMPDIR="${TMPDIR:-$ROOT_DIR/.tmp}"
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$ROOT_DIR/.cache/ms-playwright}"

log_info()  { echo -e "  ${GREEN}✓${NC} $*"; }
log_warn()  { echo -e "  ${YELLOW}⚠${NC} $*"; }
log_error() { echo -e "  ${RED}✗${NC} $*"; }

is_running() {
  local pidfile="$1"
  if [ -f "$pidfile" ]; then
    local pid
    pid=$(cat "$pidfile")
    if kill -0 "$pid" 2>/dev/null; then
      return 0
    fi
    rm -f "$pidfile"
  fi
  return 1
}

ensure_dirs() {
  mkdir -p "$PID_DIR" "$LOG_DIR"
  # Production frontend bundle (served by the backend) and dependency caches
  mkdir -p "$ROOT_DIR/.cache" "$ROOT_DIR/.tmp"
}

# ─── Setup ──────────────────────────────────────────────────────────

build_frontend() {
  echo -e "${BOLD}→ Building frontend...${NC}"
  local needs_build=0
  if [ ! -d "$ROOT_DIR/frontend/dist" ]; then
    needs_build=1
  elif [ -n "$(find "$ROOT_DIR/frontend/src" "$ROOT_DIR/frontend/index.html" -newer "$ROOT_DIR/frontend/dist/index.html" -print -quit 2>/dev/null)" ]; then
    needs_build=1
  fi
  if [ "$needs_build" = "1" ]; then
    if (cd "$ROOT_DIR/frontend" && npm run build >> "$LOG_DIR/frontend.log" 2>&1); then
      log_info "Frontend bundle built (backend serves it at :${PORT:-8000})"
    else
      log_error "Frontend build failed — see $FRONTEND_LOG"
      return 1
    fi
  else
    log_info "Frontend bundle up to date"
  fi
}


setup() {
  echo -e "${BOLD}→ Checking environment...${NC}"

  if ! command -v python3 &>/dev/null; then
    log_error "python3 not found. Please install Python 3.11+"
    exit 1
  fi
  log_info "Python: $(python3 --version 2>&1)"

  if ! command -v node &>/dev/null; then
    log_error "node not found. Please install Node.js 18+"
    exit 1
  fi
  log_info "Node:   $(node --version)"

  echo ""
  echo -e "${BOLD}→ Setting up backend...${NC}"
  if [ ! -d "$ROOT_DIR/venv" ]; then
    python3 -m venv "$ROOT_DIR/venv"
    log_info "Created virtual environment"
  fi
  # shellcheck disable=SC1091
  source "$ROOT_DIR/venv/bin/activate"
  pip install -q -r "$ROOT_DIR/backend/requirements.txt"
  log_info "Backend dependencies ready"

  if [ ! -f "$ROOT_DIR/.env" ]; then
    cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
    log_warn "Created .env from .env.example — please configure it"
  fi

  echo ""
  echo -e "${BOLD}→ Setting up frontend...${NC}"
  if [ ! -d "$ROOT_DIR/frontend/node_modules" ]; then
    (cd "$ROOT_DIR/frontend" && npm install --silent)
    log_info "npm packages installed"
  fi
  log_info "Frontend dependencies ready"
  echo ""
}

# ─── Start ──────────────────────────────────────────────────────────

start_backend() {
  local daemon="$1"
  # shellcheck disable=SC1091
  source "$ROOT_DIR/venv/bin/activate"

  if [ "$daemon" = "1" ]; then
    nohup python3 -m uvicorn main:app \
      --host 0.0.0.0 --port 8000 --reload \
      >> "$BACKEND_LOG" 2>&1 &
    echo $! > "$BACKEND_PID_FILE"
    log_info "Backend  started (PID $(cat "$BACKEND_PID_FILE")) → http://localhost:8000"
  else
    python3 -m uvicorn main:app \
      --host 0.0.0.0 --port 8000 --reload &
    echo $! > "$BACKEND_PID_FILE"
    log_info "Backend  started (PID $(cat "$BACKEND_PID_FILE")) → http://localhost:8000"
  fi
}

start_frontend() {
  local daemon="$1"

  # The backend serves frontend/dist in production, so only run the Vite dev
  # server when the bundle is missing.
  if [ -f "$ROOT_DIR/frontend/dist/index.html" ]; then
    log_info "Frontend served by backend → http://localhost:${PORT:-8000}"
    return 0
  fi

  if [ "$daemon" = "1" ]; then
    (cd "$ROOT_DIR/frontend" && nohup npm run dev \
      >> "$FRONTEND_LOG" 2>&1 &
      echo $! > "$FRONTEND_PID_FILE")
    log_info "Frontend started (PID $(cat "$FRONTEND_PID_FILE")) → http://localhost:5173"
  else
    (cd "$ROOT_DIR/frontend" && npm run dev &
      echo $! > "$FRONTEND_PID_FILE")
    log_info "Frontend started (PID $(cat "$FRONTEND_PID_FILE")) → http://localhost:5173"
  fi
}

do_start() {
  local daemon="${1:-0}"

  if is_running "$BACKEND_PID_FILE" || is_running "$FRONTEND_PID_FILE"; then
    log_warn "Services already running. Use '${0##*/} restart' or '${0##*/} stop' first."
    do_status
    return 1
  fi

  setup
  ensure_dirs
  build_frontend || exit 1

  echo -e "${BOLD}→ Starting services...${NC}"
  cd "$ROOT_DIR/backend"
  start_backend "$daemon"
  cd "$ROOT_DIR"
  start_frontend "$daemon"

  echo ""
  if [ "$daemon" = "1" ]; then
    echo -e "${GREEN}${BOLD}  ✦ Finance Monitor is running in the background${NC}"
    echo -e "    Logs: ${CYAN}$LOG_DIR/${NC}"
    echo -e "    Stop: ${CYAN}./${0##*/} stop${NC}"
    echo ""
  else
    echo -e "${GREEN}${BOLD}  ✦ Finance Monitor is running${NC}"
    echo -e "    Press ${YELLOW}Ctrl+C${NC} to stop all services"
    echo ""
    trap 'do_stop_quiet; exit 0' INT TERM
    wait
  fi
}

# ─── Stop ───────────────────────────────────────────────────────────

kill_pid_file() {
  local pidfile="$1" name="$2"
  if [ -f "$pidfile" ]; then
    local pid
    pid=$(cat "$pidfile")
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null
      # Wait up to 5s for graceful shutdown
      local i=0
      while kill -0 "$pid" 2>/dev/null && [ $i -lt 50 ]; do
        sleep 0.1
        i=$((i + 1))
      done
      if kill -0 "$pid" 2>/dev/null; then
        kill -9 "$pid" 2>/dev/null || true
      fi
      log_info "$name stopped (PID $pid)"
    else
      log_warn "$name was not running (stale PID $pid)"
    fi
    rm -f "$pidfile"
  fi
}

kill_port() {
  local port="$1"
  local pids
  pids=$(lsof -ti:"$port" 2>/dev/null || true)
  if [ -n "$pids" ]; then
    echo "$pids" | xargs kill -9 2>/dev/null || true
  fi
}

do_stop() {
  echo -e "${BOLD}→ Stopping services...${NC}"
  kill_pid_file "$BACKEND_PID_FILE" "Backend"
  kill_pid_file "$FRONTEND_PID_FILE" "Frontend"
  # Clean up any orphan processes on ports
  kill_port 8000
  kill_port 5173
  echo ""
  log_info "All services stopped"
  echo ""
}

do_stop_quiet() {
  kill_pid_file "$BACKEND_PID_FILE" "Backend"
  kill_pid_file "$FRONTEND_PID_FILE" "Frontend"
  kill_port 8000
  kill_port 5173
}

# ─── Status ─────────────────────────────────────────────────────────

do_status() {
  echo ""
  echo -e "${BOLD}  Service Status${NC}"
  echo -e "  ─────────────────────────────────"

  if is_running "$BACKEND_PID_FILE"; then
    local bpid
    bpid=$(cat "$BACKEND_PID_FILE")
    local mem
    mem=$(ps -o rss= -p "$bpid" 2>/dev/null | awk '{printf "%.1f MB", $1/1024}')
    echo -e "  Backend   ${GREEN}● running${NC}  PID $bpid  $mem  http://localhost:8000"
  else
    echo -e "  Backend   ${RED}● stopped${NC}"
  fi

  if is_running "$FRONTEND_PID_FILE"; then
    local fpid
    fpid=$(cat "$FRONTEND_PID_FILE")
    echo -e "  Frontend  ${GREEN}● running${NC}  PID $fpid         http://localhost:5173"
  else
    echo -e "  Frontend  ${RED}● stopped${NC}"
  fi

  echo ""
}

# ─── Logs ───────────────────────────────────────────────────────────

do_logs() {
  ensure_dirs
  local follow=0
  if [ "${1:-}" = "-f" ] || [ "${1:-}" = "--follow" ]; then
    follow=1
  fi

  if [ "$follow" = "1" ]; then
    echo -e "${BOLD}→ Following logs (Ctrl+C to quit)...${NC}"
    echo ""
    tail -f "$BACKEND_LOG" "$FRONTEND_LOG" 2>/dev/null
  else
    echo -e "${BOLD}→ Recent backend logs:${NC}"
    echo ""
    tail -80 "$BACKEND_LOG" 2>/dev/null || echo "  (no backend logs yet)"
    echo ""
    echo -e "${BOLD}→ Recent frontend logs:${NC}"
    echo ""
    tail -20 "$FRONTEND_LOG" 2>/dev/null || echo "  (no frontend logs yet)"
    echo ""
  fi
}

# ─── Main ───────────────────────────────────────────────────────────

main() {
  banner

  case "${1:-}" in
    -d|--daemon|daemon)
      do_start 1
      ;;
    stop)
      do_stop
      ;;
    restart)
      do_stop
      sleep 1
      do_start 1
      ;;
    status)
      do_status
      ;;
    logs|log)
      do_logs "${2:-}"
      ;;
    -h|--help|help)
      echo "Usage: ${0##*/} [command]"
      echo ""
      echo "Commands:"
      echo "  (none)          Start in foreground (Ctrl+C to stop)"
      echo "  -d, --daemon    Start as background daemon"
      echo "  stop            Stop all services"
      echo "  restart         Restart all services (daemon mode)"
      echo "  status          Show service status"
      echo "  logs [-f]       Show recent logs (-f to follow)"
      echo "  help            Show this help"
      echo ""
      ;;
    "")
      do_start 0
      ;;
    *)
      log_error "Unknown command: $1"
      echo "  Run '${0##*/} help' for usage."
      exit 1
      ;;
  esac
}

main "$@"
