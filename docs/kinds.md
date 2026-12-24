# Kinds

The Contract's `kind` says what the derived library is in relation to
its upstream. It is asked once, before any evidence, and it decides which
evidence exists.

| | `replace` | `synthetic` | `fork` |
|---|---|---|---|
| What it is | an existing dependency, cut down to what the application uses | a library or program built from references; a port to another language | a repository that started as the upstream's tree and keeps changing |
| Inventory | yes: `[tools].inventory`, `inventory.json` | none | none: the whole tree is in scope |
| Coupling guard | once, for the application | once per application it is for | none: a fork replaces no installed package |
| Baseline | the upstream, measured before any code | none, unless a reference can be measured where the code will run | none: the fork and its upstream are one tree |
| Stages | `baseline` to `detached` | starts at `oracle` (an anchor has tests to triage) or `shadow` | always `detached` |
| Default preset | `balanced` | `balanced` | `watch`: nothing is ported unasked |
| Unit of judgment | one upstream commit, cited to a call site in the inventory | one upstream commit that touches a mapped path | a topic: one `DIVERGENCES.md` entry that upstream commits are filed under |
| `knork verify` passes when | the check passes, every upstream test in scope is triaged, no measure tied to a motive is worse | the same | the check passes and every upstream test the fork changed or dropped has a reason |

## When to choose each

**`replace`**: your application imports a package and uses a small part
of it, and the rest costs you something you can measure: megabytes,
seconds, dependencies, exposure. The inventory is what makes relevance
computable: an upstream change matters when it reaches a call site you
have. Do not choose it when the coupling guard says `stop` (other
installed packages depend on the upstream, or it is a framework that
calls your code); the [concept doc](concept.md) lists the ways out and
the alternatives.

**`synthetic`**: there is no dependency to take an inventory of. You are
building something new from one or more references (an existing project,
a spec, API docs), porting a library or a tool to another language, or
rebuilding a program you run and do not import. You name the
capabilities; the references' tests, ported into your language's test
runner, and a differential run against the reference are the oracle. A
library built this way still ends up in an application: the skill offers
to find yours (it reads lockfiles on this machine and nothing else) and
runs the coupling guard on each one you choose, since another package
there may keep the original installed.

**`fork`**: you already have the upstream's tree with your own commits on
it, you intend to keep changing it, and you still want to know what the
upstream does. knork computes what you changed (`knork drift`), groups
upstream commits into topics, and records your stance on each (keep,
take, undecided) instead of merging. Choose it over `replace` when you
want the whole project and its layout, not a subset.

Moving between kinds is a new scope doc, not an amendment.
