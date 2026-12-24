#!/bin/sh
# A stand-in for an inventory tool an agent wrote, in sh and awk so the
# suite shows knork reads only what a tool prints. Upstream id `up`: every
# `fatlib.<name>(` under ./src is one call.
touch "$KNORK_CACHE/ran"
files=$([ -d src ] && find src -name '*.py' -type f | sort)
awk -v executed="${KNORK_TEST_EXECUTED:-}" '
{
    rest = $0
    while (match(rest, /fatlib\.[A-Za-z_][A-Za-z0-9_]*\(/)) {
        name = substr(rest, RSTART + 7, RLENGTH - 8)
        if (!(FILENAME in seen)) { seen[FILENAME] = 1; paths[++npaths] = FILENAME }
        if (!(name in calls)) names[++nnames] = name
        calls[name] = calls[name] (calls[name] == "" ? "" : ", ") "{\"path\": \"" FILENAME "\", \"line\": " FNR "}"
        rest = substr(rest, RSTART + RLENGTH)
    }
}
END {
    printf "{\"upstreams\": {\"up\": {\"files\": ["
    for (i = 1; i <= npaths; i++) printf "%s\"%s\"", (i > 1 ? ", " : ""), paths[i]
    printf "], \"symbols\": {"
    for (i = 1; i <= nnames; i++) printf "%s\"%s\": {\"calls\": [%s]}", (i > 1 ? ", " : ""), names[i], calls[names[i]]
    printf "}"
    if (executed != "") printf ", \"executed\": {\"files\": {\"fatlib/__init__.py\": 3}}"
    print "}}}"
}' $files /dev/null
