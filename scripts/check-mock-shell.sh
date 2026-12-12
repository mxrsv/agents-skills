#!/usr/bin/env bash
# check-mock-shell.sh <mock.html>... — mock có dựng trên khung chung không (rules/frontend.md mục 9, "One shell").
#   1. <html> mang data-mock-shell="N"; N chọn đúng template: 1 = templates/mock-shell.v1.html (rail, đóng băng),
#      2 = templates/mock-shell.html (thanh trên). Số lạ → lỗi.
#   2. Các khối SHELL (CSS, khung HTML, JS) giống hệt template cùng phiên bản; mock chỉ được sửa hai khối MOCK.
#   3. CSS của mock không đụng tới selector của khung.
#   4. Phiên bản 2: chạy scripts/check-mock-render.mjs (gồm trường replaces: giữ/bỏ chức năng của màn cũ)
#      và scripts/check-mock-css.mjs (hex, bo góc gõ tay, khoảng cách ngoài thang, màu nhấn tô vùng lớn);
#      render: kiểm khai báo MOCK và render MỌI tổ hợp trục trong Node
#      (bắt render lỗi, stage rỗng, undefined/NaN, emoji, em dash, preset sai, notShown thiếu hành vi).
#   5. v2 redesigns (replaces not null): scripts/mock-inventory.mjs check compares the old screen's controls and
#      displayed info (inventory-old.json next to the mock) with the mock; anything missing and not in replaces.dropped fails.
# Không kiểm: bố cục, fit, CSS trong trình duyệt — mở trang (hoặc chụp bằng ?capture=1) để xem.
# Chạy: bash ~/.claude/scripts/check-mock-shell.sh path/to/mock.html   (exit 1 nếu lệch, 2 nếu gọi sai)
set -u
DIR="$HOME/.claude"
[ $# -gt 0 ] || { echo "dùng: check-mock-shell.sh <mock.html>..." >&2; exit 2; }

template_for() {
  case "$1" in
    1) echo "$DIR/templates/mock-shell.v1.html" ;;
    2) echo "$DIR/templates/mock-shell.html" ;;
    *) return 1 ;;
  esac
}

# In các khối SHELL: từ dòng mốc SHELL tới dòng mốc MOCK kế tiếp hoặc tới </script>.
shell_blocks() {
  awk 'index($0, "---------- SHELL (do not edit) ----------") { on = 1 }
       index($0, "---------- MOCK:") || index($0, "</script>") { on = 0 }
       on' "$1"
}

# CSS của mock: từ dòng mốc "MOCK: stage CSS" tới </style>.
mock_css() { awk 'index($0, "---------- MOCK: stage CSS") { on = 1 } index($0, "</style>") { on = 0 } on' "$1"; }
SHELL_SELECTORS_V1='#rail|#canvas|#grip|#copy|#hide|\.presets|\.opts|\.gaps|rail-min|shell-error'
SHELL_SELECTORS_V2='#sh-[a-z]|\.sh-[a-z]'

bad=0
for f in "$@"; do
  if [ ! -f "$f" ]; then echo "❌ $f: không có file"; bad=1; continue; fi
  ver=$(grep -o '<html[^>]*data-mock-shell="[^"]*"' "$f" | head -1 | sed 's/.*data-mock-shell="\([^"]*\)".*/\1/')
  if [ -z "$ver" ]; then
    echo "❌ $f: <html> thiếu data-mock-shell — chưa dựng từ templates/mock-shell.html"; bad=1; continue
  fi
  template=$(template_for "$ver") || { echo "❌ $f: data-mock-shell=\"$ver\" không có template tương ứng (chỉ có 1 và 2)"; bad=1; continue; }
  [ -f "$template" ] || { echo "❌ thiếu $template" >&2; exit 2; }
  want=$(shell_blocks "$template")
  [ -n "$want" ] || { echo "❌ không tìm thấy khối SHELL trong $template" >&2; exit 2; }
  if [ "$ver" = 2 ]; then selectors=$SHELL_SELECTORS_V2; else selectors=$SHELL_SELECTORS_V1; fi
  if mock_css "$f" | grep -qE "$selectors"; then
    echo "❌ $f: CSS của mock đụng tới khung: $(mock_css "$f" | grep -oE "$selectors" | sort -u | tr '\n' ' ')"; bad=1; continue
  fi
  if [ "$(shell_blocks "$f")" != "$want" ]; then
    echo "❌ $f: khối SHELL khác template v$ver — chỉ sửa hai khối MOCK"
    diff <(printf '%s\n' "$want") <(shell_blocks "$f") | head -6
    bad=1; continue
  fi
  if [ "$ver" = 1 ]; then echo "✅ $f (v1, chỉ kiểm khung)"; continue; fi
  command -v node >/dev/null 2>&1 || { echo "⚠️  $f: khung đúng (v2) nhưng không có node nên bỏ qua kiểm render"; continue; }
  extra=""
  [ "$(cd "$(dirname "$f")" && pwd)/$(basename "$f")" = "$template" ] && extra="--allow-demo"
  node "$DIR/scripts/check-mock-render.mjs" "$f" $extra || bad=1
  [ -n "$extra" ] || node "$DIR/scripts/check-mock-css.mjs" "$f" || bad=1
  if [ -z "$extra" ] && node --input-type=module -e 'import { readMock } from "'"$DIR"'/scripts/mock-lib.mjs"; process.exit(readMock(process.argv[1]).replaces ? 0 : 1)' "$f" 2>/dev/null; then
    node "$DIR/scripts/mock-inventory.mjs" check "$f" || bad=1
  fi
done
exit $bad
