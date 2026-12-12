#!/usr/bin/env bash
# Cập nhật dữ liệu thật cho Gold Academy (chạy trên server bằng systemd timer).
#   refresh_data.sh prices    đổi giá MT5 tự xuất sang dữ liệu của trang; FRED mỗi ngày một lần
#   refresh_data.sh drills    dò lại mẫu tín hiệu trên giá thật
#   refresh_data.sh calendar  khởi động lại MT5 vài phút để xuất lại toàn bộ lịch kinh tế (chủ nhật)
set -euo pipefail
ROOT=/opt/ftmo
OUT=$ROOT/data/market
WINE_HOME=/home/ftmodeploy
MT5=$WINE_HOME/.mt5/drive_c/MT5
FILES=$WINE_HOME/.mt5/drive_c/users/ftmodeploy/AppData/Roaming/MetaQuotes/Terminal/Common/Files
as_mt5=(sudo -u ftmodeploy env DISPLAY=:99 "XAUTHORITY=$WINE_HOME/.vnc/Xauthority" "WINEPREFIX=$WINE_HOME/.mt5" WINEDEBUG=-all "HOME=$WINE_HOME")

ingest() {
  cd "$ROOT/academy"
  python3 -m app.ingest --mt5-dir "$FILES" --out "$OUT" "$@"
  chmod 644 "$OUT"/*.csv "$OUT"/*.json
}

drills() {
  cd "$ROOT"
  docker compose run --rm --no-deps -T -v "$OUT:/out" -e MARKET_DATA_DIR=/out api python -m app.build_drills </dev/null
  chmod 644 "$OUT"/*.json
}

prices() {
  if [ -n "$(find "$OUT/macro.json" -mmin -720 2>/dev/null)" ]; then ingest --skip-macro; else ingest; fi
}

calendar() {
  # Đăng nhập theo đúng tài khoản mà dịch vụ ftmo-mt5 đang dùng.
  local login
  login=$(systemctl show -p ExecStart --value ftmo-mt5 | grep -o '/login:[0-9]*' | head -1)
  printf '[StartUp]\r\nScript=GaCalendarExport\r\nSymbol=XAUUSD\r\nPeriod=H1\r\n' > "$MT5/ga-export.ini"
  chown ftmodeploy: "$MT5/ga-export.ini"
  cp -p "$FILES/ga_calendar.tsv" "$FILES/ga_calendar.tsv.bak"
  cp -p "$FILES/ga_calendar.done" "$FILES/ga_calendar.done.bak"
  rm -f "$FILES/ga_calendar.done"
  systemctl stop ftmo-mt5
  trap 'systemctl start ftmo-mt5' EXIT
  cd "$MT5"
  setsid "${as_mt5[@]}" wine "$MT5/terminal64.exe" /portable /profile:FTMO-DEMO ${login:+"$login"} '/config:C:\MT5\ga-export.ini' >/dev/null 2>&1 &
  for _ in $(seq 1 90); do [ -f "$FILES/ga_calendar.done" ] && break; sleep 4; done
  "${as_mt5[@]}" bash "$ROOT/scripts/stop_mt5.sh" || true
  # MT5 không xuất được (mất kết nối, tài khoản hết hạn): giữ bản cũ, không làm mất dữ liệu.
  if [ ! -f "$FILES/ga_calendar.done" ] || [ "$(wc -l < "$FILES/ga_calendar.tsv")" -lt 20000 ]; then
    mv "$FILES/ga_calendar.tsv.bak" "$FILES/ga_calendar.tsv"
    mv "$FILES/ga_calendar.done.bak" "$FILES/ga_calendar.done"
    echo "Không xuất được lịch mới, giữ lịch cũ" >&2
  fi
  ingest
  drills
}

case "${1:-}" in
  prices) prices ;;
  drills) drills ;;
  calendar) calendar ;;
  *) echo "Cách dùng: $0 prices|drills|calendar" >&2; exit 2 ;;
esac
