# Divergence detail template

`DIVERGENCES.md` is an index: an entry holds fixed fields and nothing
else. When an entry needs more than its fields can say, the rest goes in
`.knork/<name>/divergences/<id>-<slug>.md` (slug: lowercase letters,
digits and hyphens), and the entry links it:

```markdown
- Detail: divergences/D7-asyncio-workers.md
```

The first line of the file must be `# <id>: <what>`. `knork validate`
refuses a `Detail:` that points nowhere and a file under `divergences/`
that no entry links.

Write one when the topic has more than one workable option, overlaps an
entry whose stance is `keep`, is entangled with another topic, or the
evidence is incomplete. The stance and its date stay on the entry: this
file gives the reasons and never decides. Copy everything below the line.

---

# D<n>: <what>

## What it is

<!-- What the upstream has (or the fork has) and the other side lacks, in terms of behavior. Two or three sentences. -->

## Evidence

<!-- Ledger ids and shas of the commits; the files they touch; `applies`, `conflicts` and `overlaps` from `knork changes`; the fork's own changes to those files from `knork drift`; other entries whose Paths they cover. -->

## Assessment

<!-- The workable options, numbered, each with its cost in the fork. Which one the `Proposed:` line recommends and why. -->

## What would change this

<!-- The observation that would reverse the stance: a measurement, a consumer's need, an upstream release. Specific enough that a later sync can check it. This is the long form of the entry's `Revisit:`. -->

## Not established

<!-- What the evidence above does not show: what was not run, not read, or only inferred. "Applies cleanly" is not "works". -->
