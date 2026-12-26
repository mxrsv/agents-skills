#!/usr/bin/env bash
# Render the owner's text rules for agents that cannot read ~/.claude natively, from one source:
# ~/.claude/CLAUDE.md + the active output style + rules/ + templates/<target>-extra.md.
#   (no args)  write every local target: ~/.codex/AGENTS.md (codex) and ~/.gemini/GEMINI.md (gemini, read by
#              Antigravity as its global rule; verified with agy 1.5.21 on 2026-12-12).
#   --check    write nothing; exit 1 when a local target is missing, hand-edited or behind its sources.
#   --cloud    print a setup script for a claude.ai/code cloud environment on stdout (+ cloud-extra.md).
#              It writes ~/.claude/CLAUDE.md in the VM and downloads CLOUD_PATHS from the public repo. The output
#              holds the private CLAUDE.md: never commit it.
#              Use: render-agent-rules.sh --cloud | pbcopy → paste into the environment's Setup script.
# The git hooks (scripts/git-hooks/post-commit, post-merge) run this after every commit and pull in ~/.claude.
# Never edit a target by hand: target-only text belongs in templates/<target>-extra.md (tracked).
# Each target's line 2 records the source revision and the sha256 of everything below the header;
# --check re-renders and compares, so a hand edit and a stale copy both fail.
set -euo pipefail
SRC="${AGENT_RULES_SRC:-$HOME/.claude}"
MODE=write
case "${1:-}" in
  --check) MODE=check ;;
  --cloud) MODE=cloud ;;
  "") ;;
  *) echo "usage: $0 [--check | --cloud]" >&2; exit 2 ;;
esac
EOF_MARK="__AGENT_RULES_EOF__"
# What a cloud VM downloads from the public repo at setup, instead of carrying it in the script: the script box
# takes a file of at most 64 KB. CLAUDE.md is private, so it is the only file the script itself contains.
# Always-loaded rules are inlined in CLAUDE.md; downloading them too would load them twice.
CLOUD_RAW="https://raw.githubusercontent.com/mxrsv/agents-skills/main"
CLOUD_PATHS="agents rules/docs.md rules/frontend.md rules/github-actions.md rules-on-demand/visual-defaults.md templates/spec.template.md templates/mock-shell.html templates/mock-shell.v1.html scripts/check-mock-shell.sh scripts/check-mock-render.mjs scripts/check-mock-css.mjs scripts/mock-inventory.mjs scripts/mock-lib.mjs scripts/mock-stamp.sh scripts/layout-check.mjs scripts/docs-anchors.sh skills/build-review skills/detail-review skills/grilling skills/kyant-intent skills/kyant-ui-rules skills/mock-review skills/polish-pass skills/run-agents skills/tdd skills/ux-state-review skills/write-rule"
CLOUD_MAX_BYTES=64000
# Antigravity truncates a rule file over 24,000 bytes on a line boundary; refuse instead of losing the tail.
GEMINI_MAX_BYTES=24000

# Active output style (settings.json → outputStyle, matched against `name:` in output-styles/*.md).
# Codex, Antigravity and cloud sessions do not read this machine's output style, so its body is inlined.
STYLE_NAME=$(jq -r '.outputStyle // empty' "$SRC/settings.json" 2>/dev/null || true)
STYLE_FILE=""
[ -n "$STYLE_NAME" ] && STYLE_FILE=$(grep -lx "name: $STYLE_NAME" "$SRC"/output-styles/*.md 2>/dev/null | head -1 || true)

strip_frontmatter() {
  awk 'NR==1 && $0=="---" { infm=1; next } infm && $0=="---" { infm=0; next } !infm' "$1"
}
# True when the file's frontmatter has `paths:` (Claude Code loads it only when a matching file is read).
is_path_scoped() {
  awk 'NR==1 { if ($0 != "---") exit 1; next } $0 == "---" { exit 1 } /^paths:/ { found=1; exit 0 } END { exit !found }' "$1"
}
# "`a`, `b`" from a path-scoped file's `paths:` list.
paths_of() {
  awk 'NR==1 { next } $0 == "---" { exit } /^  - / { sub(/^  - /, ""); gsub(/"/, ""); printf "%s`%s`", sep, $0; sep=", " }' "$1"
}

# Always include the workflow. Local clients read domain files by path.
# Cloud also receives the domain files alongside the generated entry point.
for file in CLAUDE.md rules/{workflow,docs,frontend,github-actions}.md rules-on-demand/visual-defaults.md; do
  [ -s "$SRC/$file" ] || { echo "Missing instruction source: $file" >&2; exit 1; }
done
if grep -Eq 'rules/(core|docs)/' "$SRC/CLAUDE.md"; then
  echo "Migrate the private CLAUDE.md before rendering. It still references retired rules." >&2
  exit 1
fi
if is_path_scoped "$SRC/rules/workflow.md"; then
  echo "Workflow must be always loaded" >&2
  exit 1
fi

target_out() {
  case "$1" in
    codex) echo "$HOME/.codex/AGENTS.md" ;;
    gemini) echo "$HOME/.gemini/GEMINI.md" ;;
  esac
}

platform_note() {
  case "$1" in
    codex) printf '%s\n' "> **Platform limit:** Codex only receives the TEXT layer. Claude Code's \`file-guard.sh\` hook" \
      "> does not run here. Follow the linked rules by discipline, not by enforcement." ;;
    gemini) printf '%s\n' "> **Platform limit:** Antigravity only receives the TEXT layer of the owner's Claude Code rules." \
      "> Path-scoped rules are not inlined (Antigravity caps a rule file at 24 KB); read them as listed at the end." ;;
    cloud) printf '%s\n' "> **Platform limit:** a cloud session only receives the TEXT layer. Hooks from the owner's" \
      "> \`~/.claude/settings.json\` (e.g. \`file-guard.sh\`) do not run here. Follow the linked rules by discipline." ;;
  esac
}

# Everything below the two header lines; its sha256 goes into the header.
render_body() {
  target=$1
  extra="$SRC/templates/$target-extra.md"
  [ -f "$extra" ] || { echo "❌ missing $extra — stopping so $target keeps its own section" >&2; exit 1; }
  echo
  platform_note "$target"
  echo
  cat "$SRC/CLAUDE.md"
  if [ -n "$STYLE_FILE" ]; then
    echo; echo "---"; echo
    strip_frontmatter "$STYLE_FILE"
  fi
  for f in "$SRC"/rules/*.md; do
    is_path_scoped "$f" && continue
    echo; echo "---"; echo
    strip_frontmatter "$f"
  done
  echo; echo "---"; echo
  echo "# Path-scoped rules (not inlined)"
  echo
  echo "Before reading, creating or editing matching files, read the rule file in full and follow it."
  echo
  for f in "$SRC"/rules/*.md; do
    is_path_scoped "$f" || continue
    echo "- $(paths_of "$f") → \`~/.claude/${f#"$SRC"/}\`"
  done
  echo; echo "---"; echo
  cat "$extra"
}

source_rev() {
  rev=$(git -C "$SRC" rev-parse --short HEAD 2>/dev/null || echo none)
  if [ -n "$(git -C "$SRC" status --porcelain -- rules rules-on-demand templates output-styles 2>/dev/null)" ]; then
    rev="$rev+uncommitted"
  fi
  echo "$rev"
}

sha_of() { shasum -a 256 | cut -c1-16; }

# Full file: two header lines + body.
render_file() {
  body=$(mktemp "${TMPDIR:-/tmp}/agent-rules-body.XXXXXX")
  render_body "$1" > "$body"
  echo "<!-- GENERATED by ~/.claude/scripts/render-agent-rules.sh — do NOT edit by hand; edit ~/.claude and commit (the git hooks re-render). -->"
  echo "<!-- source-rev: $(source_rev) · content-sha256: $(sha_of < "$body") · sources: CLAUDE.md, output style, rules/, templates/$1-extra.md -->"
  cat "$body"
  rm -f "$body"
}

check_target() {
  target=$1; out=$(target_out "$target")
  [ -f "$out" ] || { echo "❌ $target: $out is missing — run render-agent-rules.sh"; return 1; }
  want=$(render_body "$target" | sha_of)
  recorded=$(sed -n 2p "$out" | sed -n 's/.*content-sha256: \([0-9a-f]*\).*/\1/p')
  actual=$(tail -n +3 "$out" | sha_of)
  rev=$(sed -n 2p "$out" | sed -n 's/.*source-rev: \([^ ]*\).*/\1/p')
  if [ -z "$recorded" ]; then
    echo "❌ $target: $out has no content hash (rendered by an older script) — run render-agent-rules.sh"; return 1
  elif [ "$actual" != "$recorded" ]; then
    echo "❌ $target: $out was edited by hand (body hash $actual ≠ recorded $recorded) — run render-agent-rules.sh"; return 1
  elif [ "$want" != "$recorded" ]; then
    echo "❌ $target: $out is stale (rendered from $rev; sources changed since) — run render-agent-rules.sh"; return 1
  fi
  echo "✅ $target: $out matches its sources (rendered from $rev)"
}

write_target() {
  target=$1; out=$(target_out "$target")
  mkdir -p "$(dirname "$out")"
  tmp_out=$(mktemp "${out}.tmp.XXXXXX")
  trap 'rm -f "$tmp_out"' EXIT
  render_file "$target" > "$tmp_out"
  size=$(wc -c < "$tmp_out" | tr -d ' ')
  if [ "$target" = gemini ] && [ "$size" -gt "$GEMINI_MAX_BYTES" ]; then
    echo "❌ gemini: $size bytes > $GEMINI_MAX_BYTES; Antigravity would cut the tail. Shorten the always-loaded rules." >&2
    exit 1
  fi
  chmod 0644 "$tmp_out"
  mv "$tmp_out" "$out"
  trap - EXIT
  echo "✅ wrote $out ($(wc -l < "$out" | tr -d ' ') lines, $size bytes)"
}

# One heredoc command that writes stdin to $HOME/.claude/<$1> when the setup script runs.
emit_file() {
  body=$(cat)
  if printf '%s\n' "$body" | grep -qx "$EOF_MARK"; then
    echo "❌ $1 contains the line $EOF_MARK — change EOF_MARK" >&2; exit 1
  fi
  printf 'mkdir -p "$HOME/.claude/%s"\n' "$(dirname "$1")"
  printf "cat > \"\$HOME/.claude/%s\" <<'%s'\n%s\n%s\n" "$1" "$EOF_MARK" "$body" "$EOF_MARK"
}

render_cloud_setup() {
  rules=$(render_file cloud)
  echo "#!/bin/bash"
  echo "# GENERATED by ~/.claude/scripts/render-agent-rules.sh --cloud — re-render and paste again instead of editing."
  echo "# Rules bundle $(printf '%s\n' "$rules" | sed -n 2p | sed -n 's/.*content-sha256: \([0-9a-f]*\).*/\1/p'): the hash changes with the content, so a new paste rebuilds the environment cache."
  echo '# This overwrites ~/.claude files, so it must never run where they are the source.'
  echo 'if [ -e "$HOME/.claude/.git" ]; then echo "❌ ~/.claude is the source repo here; this script is for a cloud VM only" >&2; exit 1; fi'
  printf '%s\n' "$rules" | emit_file CLAUDE.md
  files=$(git -C "$SRC" ls-files -- $CLOUD_PATHS)
  cat <<SETUP
# Rules, agents and skills come from the owner's public repo, file by file: the cloud GitHub proxy answers 403 for an
# archive of a repo that is not attached to the session. A failed download never blocks the session.
files="$files"
src=\$(mktemp -d)
printf '%s\n' \$files | xargs -P 8 -I{} curl -fsSL --retry 3 --retry-all-errors --max-time 20 --retry-max-time 20 --remove-on-error --create-dirs -o "\$src/{}" "\${AGENT_RULES_RAW:-$CLOUD_RAW}/{}" || true
missing=0
for f in \$files; do
  [ -s "\$src/\$f" ] || { missing=\$((missing + 1)); continue; }
  mkdir -p "\$HOME/.claude/\$(dirname "\$f")"
  cp "\$src/\$f" "\$HOME/.claude/\$f"
  case "\$f" in *.sh) chmod +x "\$HOME/.claude/\$f" ;; esac
done
if [ "\$missing" = 0 ]; then echo "✅ wrote ~/.claude/CLAUDE.md, rules, agents and skills for cloud sessions"
else echo "⚠️ could not download \$missing files from mxrsv/agents-skills"; fi
rm -rf "\$src"
true
SETUP
}

case "$MODE" in
  cloud)
    # Render into a temp file first so a mid-way error never leaves a cut-off script in the clipboard.
    tmp_out=$(mktemp "${TMPDIR:-/tmp}/agent-rules.XXXXXX")
    trap 'rm -f "$tmp_out"' EXIT
    render_cloud_setup > "$tmp_out"
    size=$(wc -c < "$tmp_out" | tr -d ' ')
    [ "$size" -le "$CLOUD_MAX_BYTES" ] || { echo "❌ cloud: $size bytes > $CLOUD_MAX_BYTES; the setup script box refuses a larger file." >&2; exit 1; }
    cat "$tmp_out"
    echo "✅ printed the cloud setup script ($(wc -c < "$tmp_out" | tr -d ' ') bytes) — paste it into the environment's Setup script" >&2
    ;;
  check)
    rc=0
    for t in codex gemini; do check_target "$t" || rc=1; done
    exit $rc
    ;;
  write)
    for t in codex gemini; do write_target "$t"; done
    ;;
esac
