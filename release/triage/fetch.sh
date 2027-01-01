#!/bin/sh
# Saves what GitHub says about every issue and pull request, for triage.py. It only reads. Takes about six minutes and 2,000 requests.
# Usage: sh release/triage/fetch.sh OWNER/REPO NEW_FOLDER     (needs gh, signed in, and python3)
set -eu
repo=repos/$1; mkdir "$2"; cd "$2"; mkdir pr files commits checks why
git ls-remote "https://github.com/$1" HEAD | cut -f1 > main.sha
i=1; while :; do gh api "$repo/issues?state=all&sort=created&direction=asc&per_page=100&page=$i" > "all$i.json"; [ "$(python3 -I -c "import json,sys;print(len(json.load(open(sys.argv[1]))))" "all$i.json")" = 100 ] || break; i=$((i+1)); done
python3 -I -c "
import glob, json
for f in glob.glob('all*.json'):
    for x in json.load(open(f)):
        if 'pull_request' in x and x['state'] == 'open': print(x['number'])" > numbers
cat > one.sh <<'I'
repo=$1; n=$2
gh api "$repo/pulls/$n" > "pr/$n.json"
head=$(python3 -I -c "import json,sys;print(json.load(open(sys.argv[1]))['head']['sha'])" "pr/$n.json")
gh api "$repo/pulls/$n/files?per_page=100" --jq '[.[]|[.filename,.status,.sha]]' > "files/$n.json"
gh api "$repo/pulls/$n/commits?per_page=100" --jq '[.[]|[.sha,(.commit.message|test("(?m)^Signed-off-by: .+<.+>")),(.parents|length)]]' > "commits/$n.json"
gh api "$repo/commits/$head/check-runs?per_page=100" --jq '[.check_runs[]|[.id,.name,.status,.conclusion]]' > "checks/$n.json"
bad=$(python3 -I -c "import json,sys;print(next((x[0] for x in json.load(open(sys.argv[1])) if x[3]=='failure'),''))" "checks/$n.json")
if [ -n "$bad" ]; then gh api "$repo/check-runs/$bad/annotations" --jq '[.[].message]' > "why/$n.json"; fi
gh api "$repo/pulls/$n" > "pr/$n.json"   # asked twice: GitHub works out conflicts only after the first time
I
xargs -P 8 -I{} sh one.sh "$repo" {} < numbers
