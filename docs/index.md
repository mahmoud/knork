# knork

Fork and cut your dependencies.

knork lets you fork, vendor, and agentically maintain a derived
dependency.

Some dependencies are pretty huge: big memory footprint, slow on load,
1k+ providers when you just need the ones you use. Many developers are
starting to ad hoc slopfork their dependencies, just the parts they need.

knork lets you do this in a more agentically maintainable way, so you can
cut a fork while still staying subscribed to the upstream of the
dependency for potentially useful updates.

## What a knork is

- It's not a real fork, it's been cut. It's a knork.
- A knowledge- and decision-driven, agent-executed fork.
- Semi-automatically maintained derived libraries, riding the coattails
  of the upstream's changelog.
- A dependency cut down to just the necessary subset, still vaguely
  subscribed to its origin.

Subsetting, like we do for litellm, is just one application. A knork can
be an existing dependency that's getting cut down (`replace`), something
aspirational built from references (`synthetic`), or a fork you keep
changing (`fork`).

You specify the important divergences in a scope doc. A skill, run
manually or by CI, checks the upstreams for notable changes and
integrates any incremental and bugfix changes. For any major change it
writes a doc with decisioning material specific to your codebase. When
you need to add functionality, it looks for it in the upstreams, and
researches other potential upstreams that should be tracked.

The documents follow harness engineering
(https://github.com/lopopolo/harness-engineering): a short map that
routes to detail, one owner for each fact, a recorded commit for anything
that can go stale, and decisions kept so they are not argued twice.

## Why

Hard forking, forking without intention of a literal merge to upstream,
has existed for a long time. Examples in Python:
[Stackless](https://github.com/stackless-dev/stackless) early on and
[Cinder](https://github.com/facebookincubator/cinder) much later. For all
but the smaller vendored dependency, this implied a great deal of
engineering effort. Even for vendoring, one had to carefully reapply
patches over updates in order to upgrade.

Now with AI agents, it's possible to move mountains of code with the
simplest prompts. But maintaining those mountains, and retaining a
connection to the upstream, still requires special treatment. knork lets
you cut your own fork of your favorite software, with your spin on it,
come back to it later, and ask for the delta from the origin projects.

Slopforking is what people did before knork. knork is meant to be more
thorough and regimented: it strives to incorporate tests, a decision log,
and maximize maintainability.

**The scope doc.** LLMs are pretty bad at telling what's important. Hence
the scope doc. It lets you anchor on your intentions for the library, not
overly influenced by just your current usage, nor the upstream changes.
The trick is to avoid the internal library scope creeping.

**The standard.** A knork should be not just as good but actually better
than the origin, within the scope that was defined. So knork brings in
the upstream's tests.

**Forks.** Often your changes are too idiosyncratic to ever be accepted
into the upstream, but it doesn't mean you don't want to continue to
receive updates from the original repo. Vendoring often involves
reapplying patches to update, but knork takes a more flexible, agentic
approach: capturing intents and decisions instead of patches.

**When not to.** When cutting a fork, knork will do an assessment of how
fundamental a dependency is, and caution against an approach that creates
excess churn. It also checks whether anything else you install requires
the upstream: if so, the upstream stays, and you pick a way out (upgrade
that package, knork it too, drop it, or accept it) before any other work
starts.

**The tradeoff.** Knorking is signing up for more work, but it can be a
useful tradeoff. [literllm](examples.md), cut from
litellm: import 1,202.8 to 0.8 ms, memory 236.1 to 0.4 MB, installed
237.1 to 2.7 MB, each measured alone in a clean environment. An
application gets that as long as nothing else you install requires
litellm. With bq, it buys a lot more flexibility and freedom to push the
performance parts.

**The commons.** Cutting forks accelerates a tragedy of the commons. Most
knorks are going to be private, so knork specifies (and does not yet
build) a semi-anonymous registry for the reasons of a split: security,
size, speed. knork does not automatically file defects upstream; that's
antisocial behavior.

## Start here

1. Install the CLI:

   ```sh
   uv tool install knork
   ```

2. Install the skill for your agents:

   ```sh
   knork setup
   ```

3. In the repository that has the dependency, ask your agent to knork
   something: "knork litellm", "knork the uqr package out of this app",
   "knork this CLI into TypeScript", "track my fork".

knork works in any language. The CLI owns the formats and the checks;
your agent writes the analyzers with the toolchain of the language being
knorked. [Languages](languages.md) says what that looks like.

```{toctree}
:maxdepth: 2
:caption: Guide

quickstart
kinds
languages
skill
cli
examples
```

```{toctree}
:maxdepth: 2
:caption: Reference

concept
spec
registry-spec
```
