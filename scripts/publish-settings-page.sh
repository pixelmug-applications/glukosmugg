#!/usr/bin/env bash
# Build the settings WebApp and publish it to GitHub Pages (gh-pages branch, /settings/),
# so the Bubble app can open it without the computer being on. The page holds no secrets:
# the Dexcom login goes from the phone to the mug over Bluetooth only.
#
#   scripts/publish-settings-page.sh                 # gh-pages of this repo's origin
#   GLUKOSMUGG_PAGES_REMOTE=<git url> scripts/publish-settings-page.sh
#                                                    # gh-pages of another repository, for
#                                                    # example the one the bot links to
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
repo="$(git -C "$here" rev-parse --show-toplevel)"
remote="${GLUKOSMUGG_PAGES_REMOTE:-$(git -C "$repo" remote get-url origin)}"
npm --prefix "$here/webapp" run build >/dev/null

work="$(mktemp -d)"
trap 'git -C "$repo" worktree remove --force "$work" >/dev/null 2>&1 || true; rm -rf "$work"' EXIT
if git -C "$repo" ls-remote --exit-code --heads "$remote" gh-pages >/dev/null 2>&1; then
  git -C "$repo" fetch -q "$remote" gh-pages
  git -C "$repo" worktree add -q --detach "$work" FETCH_HEAD
else
  git -C "$repo" worktree add -q --detach "$work"
  git -C "$work" checkout -q --orphan gh-pages-new
  git -C "$work" rm -rfq . >/dev/null 2>&1 || true
  touch "$work/.nojekyll"
fi
rm -rf "$work/settings"
cp -R "$here/webapp/dist" "$work/settings"
git -C "$work" add -A
if git -C "$work" diff --cached --quiet; then
  echo "settings page unchanged"
else
  git -C "$work" commit -qm "Publish GlukosMugg settings page"
  git -C "$work" push -q "$remote" HEAD:refs/heads/gh-pages
  slug="$(printf '%s' "$remote" | sed -E 's#(\.git)?$##; s#.*[:/]([^/]+)/([^/]+)$#\1/\2#')"
  echo "published to gh-pages: https://$(printf '%s' "${slug%%/*}" | tr 'A-Z' 'a-z').github.io/${slug#*/}/settings/"
fi
