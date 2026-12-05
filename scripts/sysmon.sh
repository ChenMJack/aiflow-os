#!/usr/bin/env bash
# 低开销现场采样（手动启动；不常驻、不改系统）。
#
# 用法：
#   nohup nice -n 19 ionice -c3 scripts/sysmon.sh >/dev/null 2>&1 &
#   tail -f ~/sysmon.log
# 停止：kill <脚本打印的 PID>，或 pkill -f scripts/sysmon.sh
#
# 目的：卡死时最后几秒的 free/vmstat/ps/snap/journal 已落盘，
# 重启后看 ~/sysmon.log 判断是内存、swap、CPU、IO 还是某个进程。
set -u

OUT="${SYSMON_LOG:-$HOME/sysmon.log}"
INTERVAL="${SYSMON_INTERVAL:-5}"
MAX_BYTES="${SYSMON_MAX_BYTES:-5000000}"
mkdir -p "$(dirname "$OUT")"
echo "sysmon: pid=$$ out=$OUT interval=${INTERVAL}s (Ctrl-C / kill $$ to stop)"

count=0
trap 'echo "sysmon: stopping pid=$$"; exit 0' INT TERM

while true; do
  count=$((count + 1))
  {
    echo "===== $(date -Is) ====="
    free -m
    echo "-- vmstat (2 samples) --"
    vmstat 1 2 2>/dev/null | tail -n +3
    echo "-- top mem --"
    ps -eo pid,etime,rss,pcpu,args --sort=-rss 2>/dev/null \
      | head -12 | cut -c1-220
    echo "-- top cpu --"
    ps -eo pid,etime,rss,pcpu,args --sort=-pcpu 2>/dev/null \
      | head -8 | cut -c1-220
    if [ $((count % 12)) -eq 1 ]; then
      echo "-- disk --"
      df -h / 2>/dev/null | tail -1
      echo "-- snap changes --"
      snap changes 2>/dev/null | tail -5
    fi
    echo "-- kernel tail --"
    journalctl -k -n 5 --no-pager 2>/dev/null
    echo
  } >> "$OUT" 2>&1

  if [ -f "$OUT" ]; then
    size=$(stat -c%s "$OUT" 2>/dev/null || wc -c < "$OUT" 2>/dev/null || echo 0)
    if [ "$size" -gt "$MAX_BYTES" ]; then
      tail -c $((MAX_BYTES / 2)) "$OUT" > "$OUT.tmp" 2>/dev/null \
        && mv "$OUT.tmp" "$OUT"
    fi
  fi
  sleep "$INTERVAL"
done