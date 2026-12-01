/**
 * Deploy Wayseal.
 *
 *   node scripts/deploy.mjs studionet
 */
import { existsSync, readFileSync, writeFileSync, mkdirSync } from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { createClient, createAccount } from "genlayer-js";
import { studionet, testnetBradbury, localnet } from "genlayer-js/chains";
import { generatePrivateKey } from "viem/accounts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");
const NETWORKS = { studionet, bradbury: testnetBradbury, localnet };

const SPEEDRUN = "speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 6000";
const SPEEDRUN_URL = "https://www.speedrun.com/api/v1/runs/90y6pm7e";
const RAID = "raid guild us illidan Liquid tier-mn-1 mythic 9";
const RAID_URL =
  "https://raider.io/api/v1/guilds/profile?region=us&realm=illidan&name=Liquid&fields=raid_progression:tier-mn-1";

function pickAddress(receipt) {
  return (
    receipt?.data?.contract_address ||
    receipt?.to_address ||
    receipt?.recipient ||
    receipt?.txDataDecoded?.contractAddress ||
    receipt?.contractAddress ||
    receipt?.data?.contractAddress ||
    null
  );
}

function loadDeployerKey() {
  const fromEnv = process.env.PRIVATE_KEY || process.env.GENLAYER_PRIVATE_KEY;
  if (fromEnv) return fromEnv.startsWith("0x") ? fromEnv : `0x${fromEnv}`;
  const file = path.join(root, "deploy", "deployer.local.json");
  if (existsSync(file)) {
    const saved = JSON.parse(readFileSync(file, "utf8"));
    if (saved?.privateKey) {
      const key = String(saved.privateKey);
      return key.startsWith("0x") ? key : `0x${key}`;
    }
  }
  return generatePrivateKey();
}

async function quoteFees(client) {
  if (typeof client.estimateTransactionFees !== "function") return {};
  const fees = await client.estimateTransactionFees({});
  console.log("Quoted feeValue:", String(fees.feeValue), "wei");
  return { fees: { distribution: fees.distribution, feeValue: fees.feeValue } };
}

async function waitDecided(client, hash) {
  return client.waitForTransactionReceipt({
    hash,
    waitUntil: "decided",
    retries: 400,
    interval: 4000,
    fullTransaction: true,
  });
}

async function main() {
  const netName = (process.argv[2] || "studionet").toLowerCase();
  const chain = NETWORKS[netName];
  if (!chain) {
    console.error("Use: studionet | bradbury | localnet");
    process.exit(1);
  }

  const privateKey = loadDeployerKey();
  const account = createAccount(privateKey);
  console.log("Account:", account.address);

  mkdirSync(path.join(root, "deploy"), { recursive: true });
  writeFileSync(
    path.join(root, "deploy", "deployer.local.json"),
    JSON.stringify({ address: account.address, privateKey, network: netName }, null, 2)
  );

  const client = createClient({ chain, account });
  await client.initializeConsensusSmartContract();

  if (netName === "studionet" || netName === "localnet") {
    const rpc = chain.rpcUrls?.default?.http?.[0] || "https://studio.genlayer.com/api";
    console.log("Funding", account.address);
    const fundRes = await fetch(rpc, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        jsonrpc: "2.0",
        id: 1,
        method: "sim_fundAccount",
        params: [account.address, 100 * 10 ** 18],
      }),
    });
    const fundJson = await fundRes.json();
    if (fundJson.error) throw new Error("sim_fundAccount failed: " + JSON.stringify(fundJson.error));
    console.log("Fund tx:", fundJson.result);
    const balanceRes = await fetch(rpc, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        jsonrpc: "2.0",
        id: 1,
        method: "eth_getBalance",
        params: [account.address, "latest"],
      }),
    });
    const balanceJson = await balanceRes.json();
    console.log("Balance:", balanceJson.result || balanceJson.error);
  }

  const feeOpts = await quoteFees(client);
  const code = new Uint8Array(readFileSync(path.join(root, "contracts", "wayseal.py")));
  console.log("Deploying Wayseal…");
  const txHash = await client.deployContract({ code, args: [], ...feeOpts });
  console.log("  tx:", txHash);
  const receipt = await waitDecided(client, txHash);
  const address = pickAddress(receipt);
  console.log("  status:", receipt.statusName || receipt.status);
  if (!address) {
    console.error(JSON.stringify(receipt, (_, value) => (typeof value === "bigint" ? value.toString() : value), 2));
    throw new Error("no contract address");
  }
  console.log("  address:", address);

  const meta = await client.readContract({ address, functionName: "get_meta", args: [] });
  console.log("get_meta:", meta);
  if (String(meta?.version) !== "1.0.0-wayseal") {
    throw new Error("Deployed version is not 1.0.0-wayseal: " + JSON.stringify(meta));
  }
  if (String(meta?.tag) !== "quest-completion") throw new Error("tag is not quest-completion");
  if (String(meta?.category) !== "gaming") throw new Error("category is not gaming");
  if (String(meta?.llm_rule) !== "none") throw new Error("llm_rule is not none");
  if (String(meta?.pay_rule) !== "sealed_clear_only") throw new Error("pay_rule mismatch");

  for (const [spec, source] of [
    [SPEEDRUN, SPEEDRUN_URL],
    [RAID, RAID_URL],
  ]) {
    const preview = await client.readContract({ address, functionName: "preview_spec", args: [spec] });
    const parsed = typeof preview === "string" ? JSON.parse(preview) : preview;
    if (parsed?.source !== source) {
      throw new Error("preview_spec returned an unexpected URL: " + JSON.stringify(parsed));
    }
    console.log("preview", parsed.authority, parsed.source);
  }

  const explorerHost =
    netName === "bradbury"
      ? "https://explorer-bradbury.genlayer.com"
      : netName === "studionet"
        ? "https://explorer-studio.genlayer.com"
        : "";
  const payload = {
    primitive: "Wayseal",
    version: "1.0.0-wayseal",
    address,
    chainId: chain.id,
    network: netName,
    deployTx: txHash,
    explorer: explorerHost ? `${explorerHost}/address/${address}` : "",
    deployedAt: new Date().toISOString(),
    deployer: account.address,
  };
  const json = JSON.stringify(payload, null, 2);
  mkdirSync(path.join(root, "deployments"), { recursive: true });
  writeFileSync(path.join(root, "deployments", `wayseal-${chain.id}.json`), json);
  writeFileSync(path.join(root, "src", "deployed.json"), json);
  writeFileSync(path.join(root, "deployed.json"), json);
  console.log("Wrote deployments and src/deployed.json");
}

main().catch((error) => {
  console.error("Deploy failed:", error);
  process.exit(1);
});
