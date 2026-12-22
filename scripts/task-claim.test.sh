#!/usr/bin/env bash
# Live test of task-claim: creates one Linear issue in team $TEAM (default MXR), races real processes on it, trashes it.
set -uo pipefail
C="$(cd "$(dirname "$0")" && pwd)/task-claim"; T=$(mktemp -d); fail=0
KEY=$(linear issue create --team "${TEAM:-MXR}" --state Backlog --title "[TEST] task-claim, tự xoá" --description="Tự tạo bởi task-claim.test.sh" --no-input | grep -oE '[A-Z]+-[0-9]+' | head -1)
[ -n "$KEY" ] || { echo "could not create the test issue"; exit 1; }
trap 'linear issue delete "$KEY" --yes --no-input; rm -rf "$T"' EXIT
want() { local name=$1 code=$2; shift 2; "$@" >"$T/out" 2>&1; local got=$?
  if [ $got = "$code" ]; then echo "ok   $name"; else echo "FAIL $name: exit $got, want $code: $(cat "$T/out")"; fail=1; fi; }
state() { "$C" status "$KEY" | head -1 | grep -q " $1 |" && echo "ok   state $1" || { echo "FAIL state is not $1"; fail=1; }; }
race() { local r=$1 i; rm -f "$T"/r.*; for i in 1 2 3 4 5 6 7 8; do ( "$C" claim "$KEY" --agent "Racer $i" --no-pr "live test" --thread "$r-$i" >/dev/null 2>&1; echo $? >"$T/r.$i" ) & done; wait
  local won held; won=$(cat "$T"/r.* | grep -cx 0); held=$(cat "$T"/r.* | grep -cx 10)
  if [ "$won" = 1 ] && [ "$held" = 7 ]; then echo "ok   race $r: 1 won, 7 held"; else echo "FAIL race $r: $won won, $held held"; fail=1; fi
  W="$r-$(grep -lx 0 "$T"/r.* | head -1 | sed 's/.*\.//')"; }
race one; state Doing
want "winner claims again" 0 "$C" claim "$KEY" --agent X --no-pr "live test" --thread "$W"
want "late thread" 10 "$C" claim "https://linear.app/x/issue/$KEY/slug-2" --agent X --no-pr "live test" --thread late
want "stranger cannot release" 10 "$C" release "$KEY" --thread late --note "dừng ở đây"
want "holder releases" 0 "$C" release "$KEY" --thread "$W" --note "nửa chừng"; state Backlog
race two; state Doing
want "owner-approved takeover: release" 0 "$C" release "$KEY" --thread late --note "dừng ở đây" --owner-approved "cho làm thay"
want "owner-approved takeover: claim" 0 "$C" claim "$KEY" --agent X --no-pr "live test" --thread late
want "done without evidence" 12 "$C" done "$KEY" --thread late; state Doing
want "verify" 0 "$C" verify "$KEY" --thread late --did "live test" --ran "task-claim.test.sh" --result "tới bước này đều đúng" --left "không có" --no-pr "live test" --try "mở app, thấy nút là pass"; state Verify
want "waiting is not a mismatch" 0 "$C" check "$KEY"
want "done without the owner" 12 "$C" done "$KEY" --thread late; state Verify
want "owner finds a fault" 0 "$C" claim "$KEY" --agent X --no-pr "live test" --thread late; state Doing
want "watch" 0 "$C" watch "$KEY" --thread late --did "live test" --ran "task-claim.test.sh" --result "tới bước này đều đúng" --left "không có" --no-pr "live test" --until "$(date -v+7d +%F)" --pass-when "một tuần không lỗi"; state Watching
want "watching is not a mismatch" 0 "$C" check "$KEY"
want "done before the day" 12 "$C" done "$KEY" --thread late --result "chưa thấy lỗi nào"; state Watching
want "watching failed" 0 "$C" claim "$KEY" --agent X --no-pr "live test" --thread late; state Doing
want "verify again" 0 "$C" verify "$KEY" --thread late --did "live test" --ran "task-claim.test.sh" --result "tới bước này đều đúng" --left "không có" --no-pr "live test" --try "mở app, thấy nút là pass"
want "owner says ok" 0 "$C" done "$KEY" --thread late --owner-said "ok"
grep -qF "✅ $KEY Done: live test" "$T/out" && grep -qF "Chưa kiểm: không có" "$T/out" && echo "ok   report for the owner" || { echo "FAIL no report: $(cat "$T/out")"; fail=1; }; state Done
want "closed issue" 11 "$C" claim "$KEY" --agent X --no-pr "live test" --thread other
linear issue update "$KEY" --state Doing --no-input >/dev/null
want "Doing without a record" 11 "$C" claim "$KEY" --agent X --no-pr "live test" --thread other
want "no linear command" 1 env PATH=/usr/bin:/bin "$C" claim "$KEY" --agent X --no-pr "live test" --thread other
grep -q "State UNKNOWN" "$T/out" && echo "ok   it says UNKNOWN" || { echo "FAIL no UNKNOWN: $(cat "$T/out")"; fail=1; }
want "unknown issue" 1 "$C" claim "${KEY%-*}-999999" --agent X --no-pr "live test" --thread other
[ $fail = 0 ] && echo "PASS" || echo "FAILED"; exit $fail
