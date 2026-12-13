#!/usr/bin/env sh
# Deploy the live table to Vercel production from the last commit, never from the working folder,
# so nothing untracked (.env, notes) can go up. The secrets live in the Vercel project's settings:
# NEBIUS_API_KEY, SENTRY_DSN, SENTRY_AUTH_TOKEN (read-only, for the spend cap), SENTRY_ORG,
# SENTRY_API, GLASSCREEN_SECRET, GLASSCREEN_ENV=live, GLASSCREEN_DAILY_USD.
#
#     sh tools/deploy.sh
set -eu
src=tmp/deploy-src
rm -rf "$src"
mkdir -p "$src"
# LF whatever this machine's autocrlf says: the CSP hashes the inline script's LF bytes (.gitattributes too)
git -c core.autocrlf=false archive HEAD | tar -x -C "$src"
if grep -q "$(printf '\r')" "$src/public/index.html"; then echo "public/index.html has CRLF; the CSP hash would not match" >&2; exit 1; fi
vercel link --yes --project glasscreen --cwd "$src" >/dev/null
vercel deploy --prod --yes --cwd "$src"
