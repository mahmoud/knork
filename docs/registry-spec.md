# knork: split note and registry spec

Date: 2026-12-17.

Status: Specification only. Nothing in knork 2026.12 implements it. The
CLI and the skill send nothing anywhere.

## Problem

A derived library keeps drawing on an upstream's work (changelog, fixes,
tests) while removing every signal that upstream gets from a user:
downloads, issues, patches, pressure to fund it. Koren et al., "Vibe
Coding Kills Open Source", https://arxiv.org/abs/2601.15494, model that
loss of engagement.

Most derived libraries stay private, so the upstream cannot observe the
split either. This spec describes what an author could publish, by
choice, to put some of that signal back.

Precedents for collecting aggregate usage signals with consent: Debian
popcon, https://popcon.debian.org/, and Go's transparent telemetry,
https://research.swtch.com/telemetry-intro.

## Lineage in the tree

`SCOPE.md` names every upstream and its license. That part exists in v0:
it is the `[[upstream]]` tables of the Contract block.

A mapping from `[[upstream]]` to CycloneDX `pedigree.ancestors`
(https://cyclonedx.org/use-cases/pedigree) is described here and not
built. Each `[[upstream]]` with `kind = "git"` would become one ancestor
component under the derived library's component:

| Contract or lock field | `pedigree.ancestors[]` field |
|---|---|
| `[[upstream]].id` | `name` |
| `[[upstream]].package` and the pinned version | `purl` |
| `lock.toml` `pin_tag` | `version` |
| `[[upstream]].url` | `externalReferences[]` with `type: vcs` |
| `[[upstream]].license` | `licenses[].license.id` |
| `[[upstream]].roles` | `properties[]` (one name and value pair) |

The mapping is a proposal. knork 2026.12 writes no CycloneDX output.

## Split note

A split note is a short YAML document an author may choose to publish.

| Field | Type | Meaning |
|---|---|---|
| `schema` | integer | Format version |
| `id` | string | Random. Lets the author update or withdraw the note |
| `upstream` | string | Ecosystem and package, for example `PyPI:litellm` |
| `left_at` | string | The upstream version the author left at |
| `date` | string | Month only (`YYYY-MM`) |
| `reasons` | list of strings | The motive reasons (D1 in the concept doc) |
| `measured` | mapping | The scorecard baseline |
| `surface` | list of strings | Capability names |
| `kept_as` | list of strings | Roles the upstream still has |
| `exit` | list of strings | The rejoin conditions |
| `by` | string or null | Null unless the author wants to be named |

Example, using the values of the litellm worked example. It is
illustrative; the `id` is made up.

```yaml
schema: 1
id: 7c1e9a52f0b34d18
upstream: PyPI:litellm
left_at: "1.113.3"
date: 2026-12
reasons: [size, speed, security, control]
measured:
  import_ms: 1600
  import_rss_mb: 245
  modules_loaded: 2908
surface:
  - chat.json_schema
  - chat.tools
  - chat.stream
  - chat.vision
  - stt
  - image
  - pricing
  - limits
  - errors
  - usage
kept_as: [anchor, oracle, data]
exit:
  - a core distribution imports in under 0.3 s and 80 MB
by: null
```

### What it never carries

A split note carries no code, no paths, no repo and no organization.
Most derived libraries are private, and a note that identified the
application would not get published. The date is a month for the same
reason.

### What maintainers get from the aggregate

- Why users leave.
- Which subset they actually use.
- What would bring them back.

## Registry

Entries live at `<ecosystem>/<package>/<id>.yaml`. The example above
would be `PyPI/litellm/7c1e9a52f0b34d18.yaml`.

One page per upstream shows:

- counts by reason;
- the capability heat map;
- the most common rejoin conditions.

Two further uses:

- Finding an existing derived library before making another.
- Advisory fan-out.

## Submission

Submission is always a person's act. No tool submits a split note.

Anonymity needs a relay that strips the sender. That relay is future
work.

## Conduct

A derived library's maintainer reports an upstream defect only as a
normal user would: one at a time, reproduced against the upstream itself.
Tools must not batch-file findings.

knork follows this in v0. A sync files nothing and drafts nothing for an
upstream. It lists new `fix` divergences in its summary, and a person
decides whether one is worth reporting.

## Open questions

- The relay for anonymous submission: who runs it and how it strips the
  sender.
- Who hosts the registry.
