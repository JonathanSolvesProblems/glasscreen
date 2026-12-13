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
git archive HEAD | tar -x -C "$src"
vercel link --yes --project glasscreen --cwd "$src" >/dev/null
vercel deploy --prod --yes --cwd "$src"
