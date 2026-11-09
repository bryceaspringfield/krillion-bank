#!/bin/bash
# Builds the public bank page (k_browse.py with PUBLIC=1) into site/index.html and pushes it to the public repository
# bryceaspringfield/krillion-bank, served by GitHub Pages at https://bryceaspringfield.github.io/krillion-bank/. Commits only on a change.
cd /home/baspring/projects/independent/krillion/10_quizlet
G=/home/baspring/.local/bin/git
PUBLIC=1 python3 k_browse.py site/index.html.t | tail -1 && [ -s site/index.html.t ] && mv site/index.html.t site/index.html || exit 1
cd site
$G add -A
$G diff --cached --quiet && { echo "no change"; exit 0; }
$G commit -q -m "Bank as of $(date '+%b %-d, %Y, %-I:%M %p ET')" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HeJ1UA3yUubaqKDqnuopZ5"
$G push -q origin main && echo "pushed $($G rev-parse --short HEAD)"
