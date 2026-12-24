# knork: founding prompts

The prompts knork was built from, by date. Mahmoud selected, trimmed and
lightly edited them for publication; `[...]` marks a cut.

## 2026-12-17

### The problem

so litellm is pretty huge, big memory footprint for us, and pretty slow on load. here's a question: is there any tool out there that effectively maintains a "slopfork" of an upstream library for vendoring, with just the necessary subset, optionally performing other transforms (like applying patches, running additional tests, enabling intentional upgrades, searching for security issues before upgrading, etc. etc.)? looking for prior art before diving in. [...]

### Fingerprinting

other features i'm imagining are that we would fingerprint our app's usage and be able to quickly check against version and changelog of the upstream library so we continue to get some of the forward motion of the origin of our fork without the churn of upstreaming and syncing literal patches

### Riding the coattails

yeah maybe another way of thinking of this is to create a vendored library from scratch, perhaps even with actual testing parity to bigger libraries, but overall with strong ties to other references so as we automatedly maintain the library we can ride the coattails of the bigger library's changelogs. we just need to specify what the important divergences are and then we have skills for updating/incorporating new features.

### Just what we use

[...] i don't need 1k+ providers, i just need the ones we use obviously. but maybe i like some of its plugin functionality etc? I don't really care what shape the code takes as long as it works?

### The project

i'm thinking of making a project for automating these projects, calling it "waterski" for now, because the idea is that we sort of "tail" off of inspiration projects to create something that's semi-automatically maintained. I think the trick here is to avoid the internal library scope creeping. but we want to look at the changelog for things that might impact our derived project and add/adopt those. there are many dimensions we have to nail down. 1) maturity of the new functionality 2) which parts are inspiration and reference we want to anchor to vs which parts we want to transform (e.g., easy to imagine a 1:1 language fork) 3) guidance on how aggressively to adopt. [...] we need to interview the user to create a scope doc that defines the scope of the dependency. We also need some guardrails around "ecosystem" style dependencies. We want to caution against slopforking Django if their whole stack is built on that and has other Django-based plugin dependencies. So, helping derisk the motion is useful. End state is that there's a skill that can be run manually or by CI which checks the upstreams for notable changes and integrates any incremental/bugfix changes, and for any major changes outputs a markdown doc with decisioning material specific to their codebase as to whether that upstream functionality might be relevant/useful. [...] i think of a few naming angles: 1) waterski metaphor 2) it's not real fork, it's been cut, it's a knork (available on pypi) and 3) the acceleration of the tragedy of the commons this creates (and how we might combat it, maybe via a registry or sorts, and a semi-anonymous postback mechanism for the reasons of split (security, size, speed, etc.)

### Usage, intent and the tradeoff

[...] Biggest use case is for anchoring to a given application's usage surface, but yeah I guess there's some general sense of "we shouldn't lock it down too closely to our exact use case because we may want to use that thing in the near future" [...] I think the interview has to surface these and run through them, it can't be on the user to inventory everything... [...] Big problem is that LLMs are pretty bad at telling what's important. Hence the importance of the scope doc. We do _not_ want to automatically file many defects, that's actually antisocial behavior. Overall thinking about my usecase, knorking is signing up for more work, yes, but it can be a useful tradeoff. With litellm it buys me 100MB+ per worker in prod. With bq it buys me a lot more flexibility and freedom to push the performance parts. So these aspects should be clear to the user, and clear in the scope doc

### Better than the original

[...] i think it's important that the skills are engineered not for token efficiency or minimal size of the library, but rather include quite a bit of verification that the knorked library is not just as good but actually better than the origin _within the scope that was defined_. So we do want to bring in their tests.

### Forks that keep diverging

ok but. does this make affordances for the case where I knork it at a commit, then I do my own enhancements and continue to diverge. Then I want to "merge" in some of the new functionality? It's not a true merge, but it's a pretty well-specified task. [...] I doubt my fork of bq is going to be fully accepted into the origin. But I also have a lot more I want to do to my fork. But I still want to stay vaguely subscribed to the origin in case something interesting gets added there. [...]

## 2026-12-18

### Any language

yeah we need to make this language agnostic. i want to be able to knork svelte deps too. so we need to rely on the inventiveness of the calling agent [...] and like, this should even work on applications. like you can do a test: knork knork itself to typescript. [...]

## 2026-12-19

### Why now

Hard forking, or forking without intention of a literal merge to upstream has existed for a long time. Examples in Python: Stackless early on and Cinder much later. For all but the smaller vendored dependency, this implied a great deal of engineering effort. Even for vendoring, one had to carefully reapply patches over updates in order to upgrade. Now with AI agents, it's possible to move mountains of code with the simplest prompts. But maintaining those mountains, and retaining a connection to the upstream still requires special treatment. Knork lets you cut your own fork of your favorite software, with your spin on it, and come back to it later, and ask for the delta from the origin projects.

### Intents instead of patches

Often my changes are too idiosyncratic to ever be accepted into the upstream, but it doesn't mean I don't want to continue to receive updates from the original repo. Vendoring often involves reapplying patches to update, but knork takes a more flexible, agentic approach: capturing intents and decisions instead of patches.

### Slopforks and scope docs

slopfork is what people did before knork. knork is meant to be more thorough and regimented, because it strives to incorporate tests, a decision log, and maximize maintainability. [...] a scope doc allows us to anchor on our intentions for the library, not overly influenced by just our current usage, nor the upstream changes.
