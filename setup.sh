#!/bin/sh
# Run one time in each clone. Turns on the privacy hooks and gives commits a
# neutral author, because a normal git author is a person's name and email.
set -e
cd "$(dirname "$0")"
git config core.hooksPath .githooks
git config user.name "Project JOB LOSS"
git config user.email "project-job-loss@users.noreply.github.com"
[ -s .private-words ] || echo "Next: make .private-words. Every commit fails until you do."
echo "Setup done."
