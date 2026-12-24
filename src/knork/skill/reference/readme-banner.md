# README banner and LICENSE attribution

The derived library's own README opens by saying what it is: a knork of
its upstream, where the differences are recorded, and where an agent
starts. This file owns that banner and the license attribution that goes
with it.

## When

- `distribution` is `shipped` or `published`: required in the derived
  library's own README, for every kind.
- `internal`: offer it, and add it when the derived code has its own
  README.

## Placement

Immediately after the README's H1 title and any badge line, before all
other prose.

## Template

A blockquote. Fill in the `<…>` placeholders; no em dashes.

```markdown
> **<name> is a [knork](https://github.com/mahmoud/knork) of [<anchor id>](<anchor url>)**: <one clause on what it keeps, e.g. "litellm's API for four providers">. It keeps trailing <anchor id>: upstream changes are triaged on a schedule and every difference is recorded.
> Differences from <anchor id>: [`.knork/<name>/DIVERGENCES.md`](.knork/<name>/DIVERGENCES.md). Scope, policy and history: [`.knork/<name>/README.md`](.knork/<name>/README.md).
> For agents: start at `.knork/<name>/README.md`; the file formats are specified at https://raw.githubusercontent.com/mahmoud/knork/master/docs/spec.md (sections "DIVERGENCES.md" and "README.md").
```

Kind variants:

- `fork`: the first clause reads "is a [knork](https://github.com/mahmoud/knork) fork of".
- `synthetic` with no `anchor` upstream: "is built with
  [knork](https://github.com/mahmoud/knork) from references:
  [<id>](<url>), …".

Keep the pin tag out of the banner: it goes stale on every sync, and
`knork status` reports it.

## License and attribution

When the code leaves your servers (`shipped` or `published`):

- `LICENSE` keeps the upstream's copyright line or lines and its
  permission notice verbatim, and adds the derived library's own
  copyright line above them.
- It ends with one line:
  `<name> is derived from <upstream> (<url>), <SPDX>; <any excluded part under another license>, none of which is used here.`
- An Apache-2.0 upstream: also carry the upstream's `NOTICE` text into a
  `NOTICE` file.
- The README's `## License` section names both licenses. The package
  metadata's `license` is the SPDX id.
- Copyleft and network-copyleft upstreams: see `knork validate`'s
  license warnings and the publication note in `docs/concept.md`.

literllm's LICENSE is the worked example: two copyright lines (its own,
then Berri AI's), the MIT text, and the line saying it is derived from
litellm, MIT licensed outside `litellm/enterprise/`, none of which is
used.
