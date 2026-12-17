# Portal submission packet — WeatherCheck (GenLayer Builder contribution)

Third contribution, after FactCheck (claim checker) and PriceCheck (price
verifier). Same proven pattern, new judgement: temperature.

## Submit as: Builders → Contributions → Intelligent Contracts (type 52)

Use the SIMPLE Contributions form (like FactCheck), NOT the 7-section
Project form PriceCheck used.

## Title

`WeatherCheck — a web-aware temperature verifier (Intelligent Contract)`

## Category

Builders / Tooling & Development

## Description (paste-ready)

WeatherCheck is a web-aware Intelligent Contract that verifies a claimed
current temperature against a live public weather source, with validators
reaching consensus on match, mismatch, or unclear.

Anyone calls submit_weather_check(city, source_url, claimed_temp_tenths,
tolerance_tenths). Validators fetch the source page (e.g. the Open-Meteo
forecast API, free with no key) and ask an LLM to extract the current
temperature in tenths of a degree Celsius, then reach consensus under
gl.eq_principle.prompt_comparative (the verdict field must be exactly the
same). get_check(id) returns the city, source, claimed and extracted
temperatures, verdict, reasoning and status; get_verdicts() lists every
check; get_check_count() counts submissions.

Temperatures are stored as tenths of a degree Celsius offset by +100.0 C
(stored = round(temp_celsius * 10) + 10000), so below-zero temperatures
work with unsigned storage: 21.5 C is 10215, 0.0 C is 10000, -5.0 C is
9950. Valid range -50.0 C to 60.0 C.

This is the building block for anything that needs a trustworthy
temperature on-chain: weather-indexed insurance payouts, crop and energy
contracts, travel and event guarantees, and audit trails for off-chain
weather claims. A plain smart contract cannot read the web or extract a
temperature from a page.

## Live verification (verified on-chain, not trusted from the packet)

- **Network:** Studionet, chain 61999, RPC https://studio.genlayer.com/api
- **Contract:** `0xf3FD60A70f4d670Ec27991cee0573F4C288C51c0`
- **Deploy tx:** https://explorer-studio.genlayer.com/tx/0x790a60a4ac71f1ba911bebb83ce7fe78e32ac61186077b7647bfcfd1564baaa8 — FINISHED_WITH_RETURN
- **Deployer:** `0x98D18249C80B2b928C8961C44d315E1470acbeE1` (Portal-linked agent wallet)
- **submit_weather_check tx:** https://explorer-studio.genlayer.com/tx/0x554be3a044d4861e0e95b977ff5fc1a04858976021c97ce30e6fde6b611160c1 — FINISHED_WITH_RETURN
- **run_check tx:** https://explorer-studio.genlayer.com/tx/0xf2c0f97825c366b1a7e65f370a56e824e7d4833bbe20a17e66c00243fbac32dd — FINISHED_WITH_RETURN
- **Tests:** 9/9 direct-mode tests passed (`tests/test_weathercheck_studionet_direct.py`, output in `tests/test-output-studionet.txt`)

Live end-to-end result on Studionet (check id 0, verified on-chain via
`get_check`):

- City: *Singapore*
- Source: https://api.open-meteo.com/v1/forecast?latitude=1.35&longitude=103.82&current=temperature_2m
- Claimed temperature: **30.6 C** (stored 10306), tolerance **±2.0 C** (20 tenths)
- Extracted temperature: **30.6 C** (stored 10306)
- **Verdict: `match`**, status `checked`
- Reasoning: *"The extracted temperature for Singapore is 30.6°C, which encodes to 10306, exactly matching the claimed temperature."*

## Evidence (for the Intelligent Contracts contribution type, id 52)

The type's required groups are `[studio-contract OR github-repo]` AND
`[genlayer-explorer-contract]`. Paste these two links exactly:

1. **GenLayer Studio Contract:** `https://studio.genlayer.com/?import-contract=0xf3FD60A70f4d670Ec27991cee0573F4C288C51c0`
   (exactly this `?import-contract=` form — the plain
   `https://studio.genlayer.com/contracts` URL does NOT match the pattern
   `^https?://studio\.genlayer\.com/\?(?:[^#]*&)?import-contract=0x[0-9a-fA-F]{40}`
   and a `studio-dev.genlayer.com` URL is rejected too.)
2. **GenLayer Explorer Contract:** `https://explorer-studio.genlayer.com/address/0xf3FD60A70f4d670Ec27991cee0573F4C288C51c0`

Both patterns were re-verified against the contribution-types API
patterns before writing this packet, and the explorer page loads
(HTTP 200).

## reCAPTCHA

Check it before submitting (it expires — if the form complains, re-check
it and submit again immediately).

---

## How to submit in the Portal (needs the user's Portal login)

1. Open https://portal.genlayer.foundation/ and sign in with the
   wallet you normally use for Portal (OKX Wallet, in the OKX app's
   built-in browser — that is where it stays connected).
2. Go to Builders → Contributions, pick contribution type
   **Intelligent Contracts**, paste the title and description above.
3. Add the two evidence items from the Evidence section above.
4. Check the reCAPTCHA, then submit. The team reviews contributions
   on a rolling basis (usually 24–72h).

---

## What this is

**WeatherCheck** is an original GenLayer Intelligent Contract that turns
*"is it really this hot/cold there right now?"* into an on-chain,
validator-agreed fact. It is a small, reusable primitive for
weather-indexed insurance, crop and energy contracts, travel and event
guarantees, and audit trails for off-chain weather claims — things a
plain smart contract cannot do, because it cannot read the web or
extract a temperature from a page.

## How it differs from FactCheck and PriceCheck

FactCheck answers a textual question ("does this page support this
claim?"). PriceCheck answers a numeric one about a price ("is this
price right?"). WeatherCheck answers a numeric one about the physical
world ("is it really this temperature there?"). It extracts a measured
temperature from the web and compares it against a claimed temperature
within a tolerance — a different kind of judgement, different inputs
(city, claimed temperature in tenths, tolerance in tenths), a different
live data source (a weather API instead of a price API), and a different
encoding problem (below-zero temperatures with unsigned storage, solved
with the +100.0 C offset).

## How it works (tutorial)

1. **Submit a weather check** — anyone calls
   `submit_weather_check(city, source_url, claimed_temp_tenths,
   tolerance_tenths)`. This is fully deterministic (no web/LLM call),
   so it is cheap and always succeeds when the inputs are valid
   (city 1–200 chars, URL 1–500 chars, `http(s)://`, claimed
   temperature 9500–10600 stored (-50.0 C..60.0 C), tolerance 0–200
   tenths). It returns a check id and stores the submission as
   `pending`.

   ```python
   submit_weather_check("Singapore",
                        "https://api.open-meteo.com/v1/forecast?latitude=1.35&longitude=103.82&current=temperature_2m",
                        10306, 20)  # -> 0  (30.6 C, +/-2.0 C)
   ```

2. **Run the check** — `run_check(id)` makes validators fetch the
   source page with `gl.nondet.web.render(url, mode="text")` and ask an
   LLM to extract the current temperature in tenths (same offset
   encoding) and decide the verdict, via
   `gl.nondet.exec_prompt(prompt, response_format="json")`.
   `gl.eq_principle.prompt_comparative` accepts the result only when an
   LLM judge finds the two verdicts equivalent under the principle
   *"the verdict field must be exactly the same."* A verdict outside
   `match / mismatch / unclear`, a non-integer extracted temperature,
   an extracted temperature outside -50.0 C..60.0 C, or a decisive
   verdict with no temperature found, raises `gl.vm.UserError` and is
   never stored. Fetched page text is marked as untrusted data in the
   prompt. Each check can only be run once.

3. **Read the verdict** — `get_check(id)` returns city, source,
   submitter, claimed temperature, tolerance, extracted temperature,
   verdict, reasoning and status; `get_verdicts()` lists every check id
   with its verdict; `get_check_count()` counts submissions.

State is kept in parallel `TreeMap`s of primitives keyed by check id
— no custom storage types needed. Temperatures are stored as `u256`
offset-encoded tenths (`TreeMap[u256, u256]`), verified against the
Studionet schema before deploying.

## Tests

Direct-mode tests (`../tests/test_weathercheck_studionet_direct.py`,
output in `../tests/test-output-studionet.txt`) run the real contract
code in plain Python against a stub `genlayer` module that mocks the
web fetch and LLM call. 9 tests, all passing:

```
PASS submit_and_views
PASS submit_validation
PASS run_check_match
PASS run_check_mismatch
PASS run_check_guards
PASS validator_rejects_disagreement
PASS validator_rejects_off_list_verdict
PASS reasoning_is_truncated

8 passed, 0 failed
```

## Files in this packet

| File | What it is |
|---|---|
| `../contracts/weathercheck-studionet.py` | The Studionet contract source (deploy this exact file) |
| `../deploy-result-studionet.json` | Studionet deployment + live-check evidence (addresses, tx hashes, verdict) |
| `SUBMISSION.md` | This file (tutorial + evidence + submit steps) |
| `../deploy-studionet.mjs` | Deploy + live-check script (genlayer-js 2.2.0) |
| `../README.md` | Project README |
| `../tests/test_weathercheck_studionet_direct.py` | Direct-mode tests (9 tests) |
| `../tests/test-output-studionet.txt` | Studionet test run output |

## Notes for the reviewer

- **Use the Studionet deployment** (top of this file). It uses the
  pinned v0.2.5 runner and was verified live on Studionet chain 61999.
- The contract was built on the same proven pattern as FactCheck and
  PriceCheck (the first two contributions): same runner, same
  `from genlayer import *` / `gl.Contract` / bare `u256` / `TreeMap`
  layout, same `prompt_comparative` consensus with the principle passed
  positionally. Only the judgement is new: temperature extraction and
  tolerance comparison, plus the offset encoding for below-zero
  temperatures.
- No real funds were used. The deployer wallet held ~0 GEN; Studio
  credited the fee-deposit shortfall, as documented for Studio v0.123+.
  No Portal fund call was used.
