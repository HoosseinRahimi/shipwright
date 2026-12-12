#!/usr/bin/env bash
# Initialise the repo locally. Does NOT push: publishing to GitHub is your call.
#
#   bash scripts/bootstrap_repo.sh
#
# Then, when you are ready:
#   gh repo create shipwright --public --source=. --remote=origin --push
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -d .git ]; then
  git init -q
  git branch -M main
fi

cat > .gitattributes <<'GITATTR'
*.svg text eol=lf
*.p8 -diff -merge -text
GITATTR

git add -A
if git diff --cached --quiet; then
  echo "nothing to commit"
else
  git commit -q -m "feat: shipwright v0.1.0 — MCP release tool with tested guardrails"
  echo "committed: $(git log -1 --pretty=%s)"
fi

echo
echo "Repository ready at $(pwd)"
echo "Files tracked: $(git ls-files | wc -l | tr -d ' ')"
echo
echo "To publish (creates a PUBLIC repo — make sure that is what you want):"
echo "  gh repo create shipwright --public --source=. --remote=origin --push"
echo
echo "Then set the social preview, topics, and pin it — see launch/checklist.md"