# yllm divergences

Intentional differences from litellm. Each is pinned by a test once yllm
exists (the `shadow` stage); `fix` entries are where yllm is better.

## D1 (omit): no proxy, router or callbacks
- Stance: keep
- Decided: 2026-12-17 @mahmoud
- Why: The application runs no gateway, has its own fallback chain
  (`call_with_fallback`) and reports spend through its own chokepoint.
- Test: none yet
- Checked: f405c2c6772c

## D2 (fix): no client-side refusal of a model missing from the price map
- Stance: keep
- Decided: 2026-12-17 @mahmoud
- Why: litellm 1.113 and later raises before sending when it does not know
  a model, so a new model cannot be used until litellm maps it. The
  provider decides what it accepts; an unknown model has an unknown cost
  (null), not a refused call.
- Test: none yet
- Checked: f405c2c6772c

## D3 (design): own exception classes
- Stance: keep
- Decided: 2026-12-17 @mahmoud
- Why: callers only ask "transient or fatal" and read a status code.
  yllm raises its own small hierarchy instead of litellm's OpenAI-shaped
  one.
- Test: none yet
- Checked: f405c2c6772c

## D4 (fix): nothing over the network at import
- Stance: keep
- Decided: 2026-12-17 @mahmoud
- Why: litellm fetches its price map from GitHub at import unless
  environment variables stop it. yllm reads the pinned file, on first use.
- Test: none yet
- Checked: f405c2c6772c
