/**
 * Post a quest that the public record already clears, read it, and pay the hunter.
 *
 *   node scripts/demo-run.mjs
 *   node scripts/demo-run.mjs raid
 */
import { readFileSync, writeFileSync, mkdirSync } from "fs";
import path from "path";
import { fileURLToPath } from "url";
import { createClient, createAccount } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
import { generatePrivateKey } from "viem/accounts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");
const RPC = "https://studio.genlayer.com/api";

const QUESTS = {
  speedrun: {
    title: "Verify the Vice City run",
    note: "Pay the hunter when speedrun.com shows run 90y6pm7e verified under 6000s.",
    spec: "speedrun 90y6pm7e game 29d30dlp player u:61xymxr9 under 6000",
    reason: "verified_under_time",
  },
  raid: {
    title: "Liquid mythic clear",
    note: "Pay the hunter when Raider.IO shows Liquid at 9 mythic kills in tier-mn-1.",
    spec: "raid guild us illidan Liquid tier-mn-1 mythic 9",
    reason: "kills_met",
  },
};

function loadJson(file) {
  return JSON.parse(readFileSync(file, "utf8"));
}

async function fund(address) {
  const res = await fetch(RPC, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: 1,
      method: "sim_fundAccount",
      params: [address, 50 * 10 ** 18],
    }),
  });
  const body = await res.json();
  if (body.error) throw new Error(body.error.message || "fund failed");
  return body.result;
}

async function balance(address) {
  const res = await fetch(RPC, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: 1,
      method: "eth_getBalance",
      params: [address, "latest"],
    }),
  });
  const body = await res.json();
  if (body.error) throw new Error(body.error.message || "balance failed");
  return BigInt(body.result || "0x0");
}

async function balanceUntil(address, ready, tries = 20) {
  let latest = 0n;
  for (let i = 0; i < tries; i += 1) {
    latest = await balance(address);
    if (ready(latest)) return latest;
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  return latest;
}

async function quoteFees(client, write) {
  if (write && typeof client.estimateTransactionFeesForWrite === "function") {
    try {
      const fees = await client.estimateTransactionFeesForWrite(write);
      console.log("Quoted write feeValue:", String(fees.feeValue), "wei");
      return { fees: { distribution: fees.distribution, feeValue: fees.feeValue } };
    } catch (error) {
      console.log("Write fee quote failed, using the policy quote:", error.message || error);
    }
  }
  if (typeof client.estimateTransactionFees !== "function") return {};
  const fees = await client.estimateTransactionFees({});
  console.log("Quoted feeValue:", String(fees.feeValue), "wei");
  return { fees: { distribution: fees.distribution, feeValue: fees.feeValue } };
}

async function wait(client, hash, label) {
  console.log(label, hash);
  const receipt = await client.waitForTransactionReceipt({
    hash,
    waitUntil: "decided",
    retries: 400,
    interval: 5000,
    fullTransaction: true,
  });
  const status = String(receipt.statusName || receipt.status || "");
  console.log("  status:", status);
  if (/REJECT|ERROR|UNDETERMINED/i.test(status)) {
    throw new Error(label + " was not accepted: " + status);
  }
  return receipt;
}

function parse(value) {
  if (typeof value === "string") return JSON.parse(value);
  return value;
}

async function main() {
  const which = (process.argv[2] || "speedrun").toLowerCase();
  const quest = QUESTS[which];
  if (!quest) {
    console.error("Use: speedrun | raid");
    process.exit(1);
  }
  const deployed = loadJson(path.join(root, "src", "deployed.json"));
  if (!deployed.address) throw new Error("Deploy Wayseal before the demo.");
  const deployer = loadJson(path.join(root, "deploy", "deployer.local.json"));
  const sponsor = createAccount(deployer.privateKey);
  const hunterKey = generatePrivateKey();
  const hunter = createAccount(hunterKey);
  mkdirSync(path.join(root, "deploy"), { recursive: true });
  writeFileSync(
    path.join(root, "deploy", "hunter.local.json"),
    JSON.stringify({ address: hunter.address, privateKey: hunterKey }, null, 2)
  );

  const client = createClient({ chain: studionet, account: sponsor });
  await client.initializeConsensusSmartContract();
  console.log("Sponsor", sponsor.address);
  console.log("Hunter", hunter.address);
  console.log("Contract", deployed.address);
  await fund(sponsor.address);
  const fundTx = await fund(hunter.address);
  if (fundTx) await wait(client, fundTx, "fund hunter");
  const before = await balanceUntil(hunter.address, (value) => value > 0n);

  const escrow = 20000000000000000n;
  const postArgs = {
    address: deployed.address,
    functionName: "post_quest",
    args: [quest.title, quest.note, hunter.address, "3600", quest.spec],
    value: escrow,
  };
  const postHash = await client.writeContract({ ...postArgs, ...(await quoteFees(client, postArgs)) });
  await wait(client, postHash, "post_quest");

  const count = Number(await client.readContract({
    address: deployed.address,
    functionName: "get_quest_count",
    args: [],
  }));
  const questId = String(count - 1);
  console.log("Quest", questId);

  const readArgs = {
    address: deployed.address,
    functionName: "read_record",
    args: [questId],
  };
  const readHash = await client.writeContract({ ...readArgs, ...(await quoteFees(client, readArgs)) });
  await wait(client, readHash, "read_record");

  const afterRead = parse(await client.readContract({
    address: deployed.address,
    functionName: "get_quest",
    args: [questId],
  }));
  console.log("After read:", afterRead.status, afterRead.last_outcome, afterRead.last_reason);
  if (afterRead.status !== "SEALED" || afterRead.last_reason !== quest.reason) {
    throw new Error("Record did not seal: " + JSON.stringify(afterRead));
  }

  const payArgs = {
    address: deployed.address,
    functionName: "pay",
    args: [questId],
  };
  const payHash = await client.writeContract({ ...payArgs, ...(await quoteFees(client, payArgs)) });
  await wait(client, payHash, "pay");

  const finalQuest = parse(await client.readContract({
    address: deployed.address,
    functionName: "get_quest",
    args: [questId],
  }));
  const after = await balanceUntil(hunter.address, (value) => value - before === escrow);
  console.log("Final:", finalQuest.status, finalQuest.settlement_basis, "escrow", finalQuest.escrow_wei);
  console.log("Hunter delta:", (after - before).toString());
  if (finalQuest.status !== "PAID" || finalQuest.settlement_basis !== "sealed_clear" || finalQuest.escrow_wei !== "0") {
    throw new Error("Pay did not settle: " + JSON.stringify(finalQuest));
  }
  if (after - before !== escrow) {
    throw new Error("Hunter did not receive the pot. Delta " + (after - before).toString());
  }
  const report = {
    network: "studionet",
    chainId: 61999,
    address: deployed.address,
    questId,
    which,
    spec: quest.spec,
    reason: quest.reason,
    postTx: postHash,
    readTx: readHash,
    payTx: payHash,
    hunter: hunter.address,
    escrowWei: escrow.toString(),
    checkedAt: new Date().toISOString(),
  };
  writeFileSync(path.join(root, "deployments", "live-check.json"), JSON.stringify(report, null, 2));
  console.log("Live check written.");
}

main().catch((error) => {
  console.error("Demo failed:", error);
  process.exit(1);
});
