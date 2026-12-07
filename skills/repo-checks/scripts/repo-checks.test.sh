#!/usr/bin/env bash
# Tests for the repo-checks scripts. Run: bash ~/.claude/skills/repo-checks/scripts/repo-checks.test.sh
# Every repo is a throwaway under a temp folder; the user's git config is switched off so a
# global hooksPath or signing key cannot change the result. Needs gitleaks and perl.
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com
W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
pass=0; fail=0

t() { # name wanted-exit command... — run, keep the output in $W/out
  local name="$1" want="$2"; shift 2
  "$@" >"$W/out" 2>&1; local got=$?
  if [ "$got" = "$want" ]; then pass=$((pass + 1)); else
    fail=$((fail + 1)); echo "FAIL $name: exit $got, wanted $want"; sed 's/^/    /' "$W/out" | head -8
  fi
}
has() { # name text — the last command printed text
  if grep -qF -- "$2" "$W/out"; then pass=$((pass + 1)); else
    fail=$((fail + 1)); echo "FAIL $1: output lacks '$2'"; sed 's/^/    /' "$W/out" | head -8
  fi
}
is() { # name command... — a plain condition
  local name="$1"; shift
  if "$@"; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "FAIL $name"; fi
}
msg() { printf '%b' "$1" > "$W/msg"; echo "$W/msg"; }
mk() { # name — a repo with one good commit
  local d="$W/$1"
  git init -q "$d"
  ( cd "$d" && echo a > a.txt && git add a.txt && git commit -qm 'chore(repo): start' )
  echo "$d"
}
commit() { ( cd "$1" && echo "$RANDOM$RANDOM" >> a.txt && git add a.txt && git commit -qm "$2" ); }
snap() { ( cd "$1" && git status --porcelain && git config --local --list && git rev-parse HEAD && find . -path ./.git -prune -o -type f -print | sort ); }
long="fix(scan): $(printf 'x%.0s' $(seq 70))"

# --- commit-msg-check on its own
CHK="$HERE/hooks/commit-msg-check"
t "good message" 0 "$CHK" "$(msg 'fix(scan): skip empty folders\n\nBecause they hold nothing.\n')"
t "squash suffix" 0 "$CHK" "$(msg 'fix(scan): skip empty folders (#12)\n')"
t "merge message" 0 "$CHK" "$(msg "Merge branch 'main' into fix/scan\n")"
t "comment lines" 0 "$CHK" "$(msg '# written by git\nfix(scan): skip empty folders\n')"
t "no scope" 1 "$CHK" "$(msg 'fix: skip empty folders\n')"
has "no scope says so" "add a lower-case scope"
t "not conventional" 1 "$CHK" "$(msg 'Update stuff\n')"
has "not conventional says so" "type(scope): description"
t "long header" 1 "$CHK" "$(msg "$long\n")"
has "long header says so" "shorten the header to 72 characters (it has 81)"
t "body glued to header" 1 "$CHK" "$(msg 'fix(scan): skip empty folders\nBecause.\n')"
t "vietnamese, composed" 1 "$CHK" "$(msg 'fix(scan): sửa lỗi quét\n')"
has "vietnamese says so" "write the message in English"
t "vietnamese, decomposed" 1 "$CHK" "$(msg 'fix(scan): le\xcc\x82\xcc\x81n\n')"
t "quoted owner words, double quotes" 0 "$CHK" "$(msg 'fix(scan): tick it by default\n\nOwner, 2026-12-02 ("cứ cho tích sẵn đi").\n')"
t "quoted owner words, single quotes" 0 "$CHK" "$(msg "fix(scan): take them all\n\nOwner ('Duyệt, nhận hết'): it's the owner's call.\n")"
t "vietnamese beside an apostrophe" 1 "$CHK" "$(msg "fix(scan): don't sửa lỗi quét\n")"
t "codes carry the offending line" 1 "$CHK" --codes "$(msg 'fix(scan): skip folders\n\nSửa lỗi quét.\n')"
has "codes: english line" "english	Sửa lỗi quét."
t "codes" 1 "$CHK" --codes "$(msg "Update $long\n")"
has "codes: form" "form"
has "codes: length" "length"

# --- install into a repo with no hooks
R="$(mk fresh)"
before="$(snap "$R")"
t "dry run" 0 bash "$HERE/install.sh" "$R" --secret --commit-msg --dry-run
is "dry run changes nothing" [ "$before" = "$(snap "$R")" ]
t "install" 0 bash "$HERE/install.sh" "$R" --secret --commit-msg
is "hooksPath set" [ "$(git -C "$R" config --local --get core.hooksPath)" = ".githooks" ]
is "copies executable" [ -x "$R/.githooks/repo-checks/commit-msg-check" -a -x "$R/.githooks/repo-checks/secret-check" ]
is "hooks executable" [ -x "$R/.githooks/commit-msg" -a -x "$R/.githooks/pre-commit" ]
t "install twice" 0 bash "$HERE/install.sh" "$R" --secret --commit-msg
has "install twice is a no-op" "already v1"
t "status after install" 0 bash "$HERE/status.sh" "$R"

# --- real commits through the hooks
t "normal commit passes" 0 commit "$R" 'fix(scan): skip empty folders'
t "long header is refused" 1 commit "$R" "$long"
t "vietnamese message is refused" 1 commit "$R" 'fix(scan): sửa lỗi quét'
key="ghp_$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 36)"
t "staged secret is refused" 1 bash -c "cd '$R' && printf 'token = \"%s\"\n' '$key' > config.txt && git add config.txt && git commit -qm 'feat(config): add settings'"
has "secret says so" "looks like a secret"
is "secret is not echoed" bash -c "! grep -qF '$key' '$W/out'"
( cd "$R" && git rm -q --cached config.txt && rm config.txt )
t "missing gitleaks refuses" 1 env PATH=/usr/bin:/bin "$HERE/hooks/secret-check"
has "missing gitleaks says so" "gitleaks is not installed"

# --- an outdated copy
perl -pi -e 's/^# repo-checks v1/# repo-checks v0/' "$R/.githooks/repo-checks/secret-check"
t "status sees an old copy" 1 bash "$HERE/status.sh" "$R"
has "status names the fix" "install.sh --update"
t "install keeps an old copy" 0 bash "$HERE/install.sh" "$R" --secret
has "install says it kept it" "kept .githooks/repo-checks/secret-check at v0"
t "update replaces it" 0 bash "$HERE/install.sh" "$R" --secret --update
t "status after update" 0 bash "$HERE/status.sh" "$R"
git -C "$R" config --unset core.hooksPath
t "status sees hooksPath unset" 1 bash "$HERE/status.sh" "$R"

# --- a repo that already has its own hook
E="$(mk existing)"
mkdir "$E/hooks"; printf '#!/bin/sh\nexit 0\n' > "$E/hooks/commit-msg"; chmod +x "$E/hooks/commit-msg"
git -C "$E" config core.hooksPath hooks
sum="$(cksum < "$E/hooks/commit-msg")"
t "existing hook" 3 bash "$HERE/install.sh" "$E" --commit-msg
has "existing hook asks for a manual line" "MANUAL hooks/commit-msg"
is "existing hook untouched" [ "$sum" = "$(cksum < "$E/hooks/commit-msg")" ]
is "copy still installed" [ -x "$E/hooks/repo-checks/commit-msg-check" ]
t "status sees the unwired hook" 1 bash "$HERE/status.sh" "$E"

# --- repos install must not touch
S="$(mk stray)"
printf '#!/bin/sh\nexit 0\n' > "$S/.git/hooks/pre-push"; chmod +x "$S/.git/hooks/pre-push"
before="$(snap "$S")"
t "untracked hook stops install" 2 bash "$HERE/install.sh" "$S" --secret
is "stopped install changes nothing" [ "$before" = "$(snap "$S")" ]
I="$(mk inside)"; git -C "$I" config core.hooksPath .git/hooks
t "hooksPath inside .git stops install" 2 bash "$HERE/install.sh" "$I" --secret
t "status with nothing installed" 1 bash "$HERE/status.sh" "$S"

# --- scan and measure only read
M="$(mk measured)"
commit "$M" "$long"; commit "$M" 'fix(scan): sửa lỗi quét'
before="$(snap "$M")"
t "scan" 0 bash "$HERE/scan.sh" "$M"
has "scan reports hooks" "hooksPath-local"
t "measure" 0 bash "$HERE/measure.sh" "$M" 50
has "measure counts" "checked 3, would refuse 2"
has "measure names the reason" "length"
is "scan and measure change nothing" [ "$before" = "$(snap "$M")" ]

echo "pass $pass, fail $fail"
[ "$fail" -eq 0 ]
