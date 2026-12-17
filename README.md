# WeatherCheck — a web-aware temperature verifier (GenLayer Intelligent Contract)

Third GenLayer Builder contribution, after FactCheck (claim checker) and
PriceCheck (price verifier). Same proven architecture: parallel `TreeMap`
storage, `gl.eq_principle.prompt_comparative` consensus with the
principle passed positionally, pinned v0.2.5 runner, deployed on
Studionet (chain 61999).

## What it does

Anyone calls `submit_weather_check(city, source_url, claimed_temp_tenths,
tolerance_tenths)`; validators fetch the source page, ask an LLM to
extract the current temperature, and reach consensus on a verdict
`match` / `mismatch` / `unclear`.

Temperatures are stored as **tenths of a degree Celsius, offset by
+100.0 C (10000 tenths)**, so negative temperatures work with `u256`
storage: `stored = round(temp_celsius * 10) + 10000`. Examples: 21.5 C
-> 10215, 0.0 C -> 10000, -5.0 C -> 9950. Valid range 9500..10600
(-50.0 C..60.0 C). Tolerance is also in tenths (20 = +/-2.0 C).

## Live deployment (Studionet, chain 61999)

- Contract: `0xf3FD60A70f4d670Ec27991cee0573F4C288C51c0`
- Deploy tx: `0x790a60a4ac71f1ba911bebb83ce7fe78e32ac61186077b7647bfcfd1564baaa8`
- Deployer: `0x98D18249C80B2b928C8961C44d315E1470acbeE1` (Portal-linked agent wallet)
- Live check 0: Singapore, claimed 30.6 C (10306) ±2.0 C, Open-Meteo API
  extracted 30.6 C (10306), verdict **match**, status checked.
  - submit tx: `0x554be3a044d4861e0e95b977ff5fc1a04858976021c97ce30e6fde6b611160c1`
  - run_check tx: `0xf2c0f97825c366b1a7e65f370a56e824e7d4833bbe20a17e66c00243fbac32dd`
- Tests: 9/9 direct-mode tests passed (`tests/test_weathercheck_studionet_direct.py`)

## Evidence URLs (Portal, type 52 Intelligent Contracts)

- Studio: https://studio.genlayer.com/?import-contract=0xf3FD60A70f4d670Ec27991cee0573F4C288C51c0
- Explorer: https://explorer-studio.genlayer.com/address/0xf3FD60A70f4d670Ec27991cee0573F4C288C51c0

## Files

| File | What it is |
|---|---|
| `contracts/weathercheck-studionet.py` | The Studionet contract source |
| `deploy-result-studionet.json` | Deployment + live-check evidence |
| `deploy-studionet.mjs` | Deploy + live-check script (genlayer-js 2.2.0) |
| `tests/test_weathercheck_studionet_direct.py` | Direct-mode tests (9 tests) |
| `tests/test-output-studionet.txt` | Test run output |
| `tests/stubs/genlayer.py` | Stub `genlayer` module for direct-mode tests |
| `submission/SUBMISSION.md` | Portal submission packet (paste-ready) |

## How to submit in the Portal (needs the user's Portal login)

1. Open https://portal.genlayer.foundation/ and sign in (OKX Wallet, in
   the OKX app's built-in browser — that is where it stays connected).
2. Builders → Contributions → contribution type **Intelligent Contracts**
   (id 52), the SIMPLE form (like FactCheck used, not the 7-section
   Project form).
3. Title: `WeatherCheck — a web-aware temperature verifier (Intelligent Contract)`
4. Add the two evidence items from `submission/SUBMISSION.md` (Studio
   Contract + Explorer Contract links above).
5. Check the reCAPTCHA, then submit. Review/points pending manual review
   (usually 24–72h).
