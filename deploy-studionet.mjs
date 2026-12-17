/* Deploy + interact with WeatherCheck on GenLayer Studionet (chain 61999).
 *
 * Usage:
 *   node deploy-studionet.mjs schema    - validate the contract code, print its schema
 *   node deploy-studionet.mjs deploy    - deploy, wait for finalization, save result
 *   node deploy-studionet.mjs check     - submit a weather check + run the live check end-to-end
 *   node deploy-studionet.mjs all       - schema + deploy + check
 *
 * The agent wallet private key is read from ~/.arguedotfun/.privkey and is
 * NEVER printed or written to any output file. Only the public address,
 * transaction hashes and contract address are recorded.
 * Results are written to deploy-result-studionet.json (no secrets in it).
 */

import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { homedir } from "node:os";
import { createClient, createAccount } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
import { ExecutionResult } from "genlayer-js/types";

const WALLET_ADDRESS = "0x98D18249C80B2b928C8961C44d315E1470acbeE1";
const CONTRACT_PATH = new URL("./contracts/weathercheck-studionet.py", import.meta.url);
const RESULT_PATH = new URL("./deploy-result-studionet.json", import.meta.url);

// Live check: Singapore current temperature from Open-Meteo's free public
// forecast API (no key needed). The claimed temperature is read from the
// API at run time and encoded as tenths offset by +100.0 C
// (stored = round(temp_celsius * 10) + 10000), with a +/-2.0 C tolerance
// (20 tenths), so the expected verdict is "match" as long as the
// validators can extract the temperature.
const CITY = "Singapore";
const SOURCE_URL =
  "https://api.open-meteo.com/v1/forecast?latitude=1.35&longitude=103.82&current=temperature_2m";
const TOLERANCE = 20n;

function loadAccount() {
  const raw = readFileSync(`${homedir()}/.arguedotfun/.privkey`, "utf8").trim();
  const key = raw.startsWith("0x") ? raw : `0x${raw}`;
  const account = createAccount(key);
  if (account.address.toLowerCase() !== WALLET_ADDRESS.toLowerCase()) {
    throw new Error(`private key does not match expected wallet ${WALLET_ADDRESS}`);
  }
  return account;
}

function loadResult() {
  if (existsSync(RESULT_PATH)) {
    return JSON.parse(readFileSync(RESULT_PATH, "utf8"));
  }
  return { network: "studionet", chain_id: 61999, wallet: WALLET_ADDRESS };
}

function saveResult(result) {
  writeFileSync(RESULT_PATH, JSON.stringify(result, null, 2) + "\n");
}

function feesFor(estimate) {
  return {
    distribution: estimate.distribution,
    ...(estimate.messageAllocations
      ? { messageAllocations: estimate.messageAllocations }
      : {}),
    feeValue: estimate.feeValue,
  };
}

async function waitFinal(client, hash, label) {
  console.log(`[${label}] waiting for finalization of ${hash} ...`);
  const receipt = await client.waitForFinalization({
    hash,
    interval: 10000,
    retries: 180,
  });
  const ok =
    receipt.txExecutionResultName === ExecutionResult.FINISHED_WITH_RETURN;
  console.log(
    `[${label}] execution: ${receipt.txExecutionResultName} (success=${ok})`,
  );
  return { receipt, ok };
}

async function fetchLiveTemperatureCelsius() {
  const res = await fetch(SOURCE_URL);
  if (!res.ok) throw new Error(`Open-Meteo request failed: ${res.status}`);
  const data = await res.json();
  const temp = data?.current?.temperature_2m;
  if (typeof temp !== "number") {
    throw new Error("Open-Meteo response has no current.temperature_2m");
  }
  return temp;
}

async function main() {
  const step = process.argv[2] || "all";
  const account = loadAccount();
  console.log("wallet:", account.address);
  const client = createClient({ chain: studionet, account });
  const result = loadResult();
  const code = readFileSync(CONTRACT_PATH);

  if (step === "schema" || step === "all") {
    console.log("[schema] requesting contract schema for code ...");
    const schema = await client.getContractSchemaForCode(code);
    console.log("[schema] OK");
    console.log(JSON.stringify(schema, null, 2).slice(0, 4000));
    result.schema_checked_at = new Date().toISOString();
    saveResult(result);
  }

  if (step === "deploy" || step === "all") {
    console.log("[deploy] estimating fees ...");
    const estimate = await client.estimateTransactionFees({
      leaderTimeunitsAllocation: 100n,
      validatorTimeunitsAllocation: 200n,
    });
    console.log("[deploy] fee estimate feeValue =", String(estimate.feeValue));
    console.log("[deploy] sending deploy transaction ...");
    const hash = await client.deployContract({
      account,
      code,
      args: [],
      fees: feesFor(estimate),
    });
    console.log("[deploy] tx hash:", hash);
    result.deploy_tx_hash = hash;
    saveResult(result);
    const { receipt, ok } = await waitFinal(client, hash, "deploy");
    const address =
      receipt?.data?.contract_address || receipt?.contract_address || null;
    console.log("[deploy] contract address:", address);
    console.log("[deploy] receipt keys:", Object.keys(receipt || {}));
    result.deploy_receipt = {
      tx_execution_result: receipt.txExecutionResultName,
      contract_address: address,
      success: ok,
    };
    result.contract_address = address;
    saveResult(result);
    if (!ok || !address) {
      console.log("[deploy] FULL RECEIPT:", JSON.stringify(receipt, null, 2).slice(0, 6000));
      throw new Error("deployment did not finalize with a successful execution result");
    }
  }

  if (step === "check" || step === "all") {
    const address = result.contract_address;
    if (!address) throw new Error("no contract address recorded; deploy first");
    console.log("[check] contract:", address);

    // Read the live temperature first so the claim matches reality.
    const liveTempC = await fetchLiveTemperatureCelsius();
    const claimedTenths = BigInt(Math.round(liveTempC * 10) + 10000);
    console.log(
      `[check] live Singapore temperature: ${liveTempC} C -> claimed stored value ${claimedTenths} (offset encoding), tolerance ${TOLERANCE} tenths (+/-2.0 C)`,
    );
    result.live_temp_celsius_at_check = liveTempC;

    const countBefore = await client.readContract({
      address,
      functionName: "get_check_count",
      args: [],
    });
    console.log("[check] check count before:", String(countBefore));

    console.log("[check] estimating submit_weather_check fees ...");
    const estSubmit = await client.estimateTransactionFeesForWrite({
      account,
      address,
      functionName: "submit_weather_check",
      args: [CITY, SOURCE_URL, claimedTenths, TOLERANCE],
    });
    const submitHash = await client.writeContract({
      account,
      address,
      functionName: "submit_weather_check",
      args: [CITY, SOURCE_URL, claimedTenths, TOLERANCE],
      fees: feesFor(estSubmit),
    });
    console.log("[check] submit_weather_check tx:", submitHash);
    result.submit_tx_hash = submitHash;
    saveResult(result);
    const submit = await waitFinal(client, submitHash, "submit_weather_check");
    result.submit_success = submit.ok;
    if (!submit.ok) {
      console.log("[check] submit receipt:", JSON.stringify(submit.receipt, null, 2).slice(0, 4000));
      throw new Error("submit_weather_check did not execute successfully");
    }
    const checkId = Number(countBefore);
    console.log("[check] new check id:", checkId);

    // NOTE: estimateTransactionFeesForWrite (sim_estimateTransactionFees)
    // rejects run_check with "Missing or invalid parameters" — the
    // simulator cannot estimate a nondeterministic (web + LLM) write.
    // Use the generic fee estimate instead, with larger timeunit
    // allocations for the LLM round (both within the 30..600 bound).
    console.log("[check] estimating run_check fees (generic estimate) ...");
    const estRun = await client.estimateTransactionFees({
      leaderTimeunitsAllocation: 300n,
      validatorTimeunitsAllocation: 500n,
    });
    const runHash = await client.writeContract({
      account,
      address,
      functionName: "run_check",
      args: [BigInt(checkId)],
      fees: feesFor(estRun),
    });
    console.log("[check] run_check tx:", runHash);
    result.run_check_tx_hash = runHash;
    saveResult(result);
    const run = await waitFinal(client, runHash, "run_check");
    result.run_check_success = run.ok;
    result.run_check_execution = run.receipt.txExecutionResultName;
    if (!run.ok) {
      console.log("[check] run receipt:", JSON.stringify(run.receipt, null, 2).slice(0, 6000));
      throw new Error("run_check did not execute successfully (may be undetermined)");
    }

    const verdict = await client.readContract({
      address,
      functionName: "get_check",
      args: [checkId],
    });
    console.log("[check] get_check result:", JSON.stringify(verdict, null, 2));
    const verdicts = await client.readContract({
      address,
      functionName: "get_verdicts",
      args: [],
    });
    console.log("[check] get_verdicts:", JSON.stringify(verdicts));
    result.live_check = {
      check_id: checkId,
      city: CITY,
      source_url: SOURCE_URL,
      claimed_temp_tenths: Number(claimedTenths),
      claimed_temp_celsius: liveTempC,
      tolerance_tenths: Number(TOLERANCE),
      verdict,
      verdicts,
    };
    saveResult(result);
  }

  console.log("DONE. Result saved to deploy-result-studionet.json (no secrets).");
}

main().catch((err) => {
  console.error("ERROR:", err && err.message ? err.message : err);
  if (err && err.stack) console.error(String(err.stack).slice(0, 3000));
  process.exit(1);
});
