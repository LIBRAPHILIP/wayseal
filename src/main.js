import deployed from "./deployed.json";
import {
  setNetwork,
  useEphemeralAccount,
  connectInjectedWallet,
  fundStudioAccount,
  probeNetworkHealth,
  readBalance,
  getActiveNetworkKey,
  getActiveAccount,
  getWalletMode,
} from "./genlayer/client.js";
import { explorerAddressUrl, explorerTxUrl, getNetwork } from "./genlayer/networks.js";
import {
  loadSavedAddress,
  saveAddress,
  deployWayseal,
  postQuest,
  readRecord,
  payQuest,
  refundQuest,
  consentUnwind,
  unwindQuest,
  appealQuest,
  finalizeQuest,
  readMeta,
  readQuests,
  previewSpec,
  summarizeConsensus,
} from "./genlayer/wayseal.js";
import {
  buildSpec,
  humanHref,
  safeHttpsHref,
  parseGenToWei,
  formatGen,
  isAddress,
  short,
  errorText,
} from "./genlayer/spec.js";

const $ = (id) => document.getElementById(id);

const TEMPLATES = [
  {
    id: "speedrun-clear",
    name: "Verified speedrun",
    authority: "speedrun",
    title: "Verify the Vice City run",
    note: "Pay when speedrun.com shows run 90y6pm7e verified for that player, game, and time.",
    fields: { run: "90y6pm7e", game: "29d30dlp", playerKind: "user", player: "61xymxr9", under: "6000", cat: "nxd1rk8q" },
  },
  {
    id: "speedrun-short",
    name: "Under the real time",
    authority: "speedrun",
    title: "A ceiling the run misses",
    note: "Same verified run, but the ceiling is 1000 seconds. The record is 5421, so it stays short.",
    fields: { run: "90y6pm7e", game: "29d30dlp", playerKind: "user", player: "61xymxr9", under: "1000", cat: "" },
  },
  {
    id: "raid-clear",
    name: "Mythic raid clear",
    authority: "raiderio",
    title: "Liquid mythic clear",
    note: "Pay when Raider.IO shows Liquid at 9 mythic kills in tier-mn-1.",
    fields: { kind: "guild", region: "us", realm: "illidan", name: "Liquid", raid: "tier-mn-1", diff: "mythic", kills: "9" },
  },
  {
    id: "raid-short",
    name: "Raid not cleared",
    authority: "raiderio",
    title: "A boss that is still standing",
    note: "Max on Area 52 is not at 1 mythic kill in the Venomous Abyss. The pot stays open.",
    fields: { kind: "character", region: "us", realm: "area-52", name: "Max", raid: "the-venomous-abyss", diff: "mythic", kills: "1" },
  },
  {
    id: "lichess-draw",
    name: "Drawn chess game",
    authority: "lichess",
    title: "A draw is not a win",
    note: "Lance5500 drew Lichess game q7ZvsdUF. The pot does not seal.",
    fields: { gameId: "q7ZvsdUF", user: "Lance5500" },
  },
];

const state = {
  address: "",
  busy: false,
  quests: [],
  meta: null,
  authority: "speedrun",
  template: "speedrun-clear",
  txHash: "",
  canAppeal: false,
  phase: "idle",
  consensus: [],
};

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function accountAddress() {
  const account = getActiveAccount();
  if (!account) return "";
  return typeof account === "string" ? account : account.address || "";
}

function setBusy(busy) {
  state.busy = busy;
  for (const id of ["btnPost", "btnPreview", "btnDeploy", "btnEphemeral", "btnWallet", "btnAppeal", "btnFinalize"]) {
    const node = $(id);
    if (node) node.disabled = busy;
  }
  for (const button of document.querySelectorAll("[data-act]")) button.disabled = busy;
}

function currentFields() {
  if (state.authority === "speedrun") {
    return {
      authority: "speedrun",
      run: $("srRun").value,
      game: $("srGame").value,
      playerKind: $("srPlayerKind").value,
      player: $("srPlayer").value,
      under: $("srUnder").value,
      cat: $("srCat").value,
    };
  }
  if (state.authority === "raiderio") {
    return {
      authority: "raiderio",
      kind: $("raidKind").value,
      region: $("raidRegion").value,
      realm: $("raidRealm").value,
      name: $("raidName").value,
      raid: $("raidSlug").value,
      diff: $("raidDiff").value,
      kills: $("raidKills").value,
    };
  }
  return { authority: "lichess", gameId: $("liGame").value, user: $("liUser").value };
}

function renderSpec() {
  const built = buildSpec(currentFields());
  $("specLine").textContent = built.spec || "—";
  $("specError").textContent = built.error || "";
  if (!built.error) $("specSummary").textContent = "";
  return built;
}

function setAuthority(authority) {
  state.authority = authority;
  for (const tab of document.querySelectorAll(".tab")) {
    const on = tab.dataset.authority === authority;
    tab.classList.toggle("is-on", on);
    tab.setAttribute("aria-selected", on ? "true" : "false");
  }
  for (const panel of document.querySelectorAll("[data-panel]")) {
    panel.hidden = panel.dataset.panel !== authority;
  }
  renderSpec();
}

function applyTemplate(id) {
  const template = TEMPLATES.find((item) => item.id === id);
  if (!template) return;
  state.template = id;
  $("title").value = template.title;
  $("note").value = template.note;
  setAuthority(template.authority);
  const fields = template.fields;
  if (template.authority === "speedrun") {
    $("srRun").value = fields.run;
    $("srGame").value = fields.game;
    $("srPlayerKind").value = fields.playerKind;
    $("srPlayer").value = fields.player;
    $("srUnder").value = fields.under;
    $("srCat").value = fields.cat;
  } else if (template.authority === "raiderio") {
    $("raidKind").value = fields.kind;
    $("raidRegion").value = fields.region;
    $("raidRealm").value = fields.realm;
    $("raidName").value = fields.name;
    $("raidSlug").value = fields.raid;
    $("raidDiff").value = fields.diff;
    $("raidKills").value = fields.kills;
  } else {
    $("liGame").value = fields.gameId;
    $("liUser").value = fields.user;
  }
  for (const button of document.querySelectorAll(".template")) {
    button.classList.toggle("is-on", button.dataset.template === id);
  }
  renderSpec();
}

function renderTemplates() {
  $("templates").innerHTML = TEMPLATES.map(
    (template) =>
      `<button type="button" class="template${template.id === state.template ? " is-on" : ""}" data-template="${esc(template.id)}">${esc(template.name)}</button>`
  ).join("");
}

function renderAccount() {
  const address = accountAddress();
  const mode = getWalletMode();
  if (!address) {
    $("accountLine").textContent = "No account yet. Studionet can fund an ephemeral account.";
    return;
  }
  const balance = state.balance == null ? "" : ` · ${formatGen(state.balance)} GEN`;
  $("accountLine").textContent = `${mode === "injected" ? "Wallet" : "Ephemeral"} ${address}${balance}`;
  if (!$("payee").value) $("payee").value = address;
}

async function refreshBalance() {
  const address = accountAddress();
  if (!address) {
    state.balance = null;
    renderAccount();
    return;
  }
  try {
    state.balance = await readBalance(address);
  } catch (error) {
    state.balance = null;
    console.warn(error);
  }
  renderAccount();
}

function renderHealth(health) {
  const pip = $("healthPip");
  pip.classList.toggle("is-ok", Boolean(health?.ok));
  pip.classList.toggle("is-bad", Boolean(health && !health.ok));
  if (!health) {
    $("healthText").textContent = "Checking the network";
    return;
  }
  $("healthText").textContent = health.ok
    ? `${health.label} · ${health.latencyMs} ms`
    : `${health.label} unreachable`;
  $("footerNet").textContent = health.label || getNetwork(getActiveNetworkKey()).label;
}

function renderLifecycle() {
  const dock = $("dock");
  dock.classList.toggle("is-live", state.phase === "submitting" || state.phase === "consensus");
  dock.classList.toggle("is-sealed", state.phase === "accepted");
  $("phaseLabel").textContent = state.phase;
  $("phaseMessage").textContent = state.message;
  $("consensusList").innerHTML = state.consensus
    .map(([key, value]) => `<div><dt>${esc(key)}</dt><dd>${esc(value)}</dd></div>`)
    .join("");
  const net = getNetwork(getActiveNetworkKey());
  const href = explorerTxUrl(net, state.txHash);
  $("txLine").innerHTML = href
    ? `<a href="${esc(href)}" target="_blank" rel="noreferrer">${esc(short(state.txHash))}</a>`
    : "";
  $("btnAppeal").hidden = !(state.canAppeal && state.txHash);
  $("btnFinalize").hidden = !(state.txHash && (state.phase === "accepted" || state.phase === "finality"));
}

function onProgress(update) {
  state.phase = update.phase || state.phase;
  state.message = update.message || state.message;
  if (update.txHash) state.txHash = update.txHash;
  if (update.transaction || update.lastRound || update.receiptStatus) {
    state.consensus = summarizeConsensus(update);
    if (update.canAppeal != null) state.canAppeal = Boolean(update.canAppeal);
  }
  renderLifecycle();
}

function deadlineLabel(quest) {
  const at = Number(quest.deadline_at);
  if (!Number.isFinite(at)) return "";
  const delta = at - Math.floor(Date.now() / 1000);
  if (delta <= 0) return "Deadline passed";
  const hours = Math.floor(delta / 3600);
  if (hours >= 48) return `${Math.floor(hours / 24)} days left`;
  if (hours >= 1) return `${hours}h left`;
  return `${Math.max(1, Math.floor(delta / 60))}m left`;
}

function actionsFor(quest) {
  const now = Math.floor(Date.now() / 1000);
  const open = quest.status === "OPEN";
  const deadline = Number(quest.deadline_at);
  const me = accountAddress().toLowerCase();
  const iAmSponsor = Boolean(me) && me === String(quest.sponsor || "").toLowerCase();
  const iAmPayee = Boolean(me) && me === String(quest.payee || "").toLowerCase();
  const myConsentDone =
    (!iAmSponsor || quest.sponsor_unwind === "1") && (!iAmPayee || quest.payee_unwind === "1");
  return {
    read: open && now < deadline,
    pay: quest.status === "SEALED",
    refund: open && now >= deadline,
    consent: open && (iAmSponsor || iAmPayee) && !myConsentDone,
    unwind: open && quest.sponsor_unwind === "1" && quest.payee_unwind === "1",
  };
}

function renderBoard() {
  const meta = state.meta;
  const net = getNetwork(getActiveNetworkKey());
  const href = explorerAddressUrl(net, state.address);
  if (!state.address) {
    $("metaLine").textContent = "Deploy Wayseal, or paste a board address.";
  } else if (meta?.version) {
    const tag = meta.tag ? ` · ${meta.tag}` : "";
    $("metaLine").textContent = `${meta.version}${tag} · ${meta.quest_count || 0} quests · LLM ${meta.llm_rule || "—"}`;
  }
  $("contractAddress").value = state.address || "";
  const link = href ? ` <a href="${esc(href)}" target="_blank" rel="noreferrer">Explorer</a>` : "";
  if (state.address && meta?.version && meta.version !== "1.0.0-wayseal") {
    $("metaLine").insertAdjacentHTML("beforeend", " · this is not Wayseal 1.0.0");
  }
  if (link && !$("metaLine").querySelector("a")) $("metaLine").insertAdjacentHTML("beforeend", link);

  if (!state.quests.length) {
    $("boardList").innerHTML = `<div class="empty">No quests on this board yet. Post one. The verified speedrun and the Liquid mythic clear are the live examples.</div>`;
    return;
  }
  $("boardList").innerHTML = state.quests
    .map((quest) => {
      const actions = actionsFor(quest);
      const outcome = quest.last_outcome ? `<span class="pill ${esc(quest.last_outcome)}">${esc(quest.last_outcome)}</span>` : "";
      const source = safeHttpsHref(quest.source);
      const page = safeHttpsHref(humanHref(quest.spec));
      const buttons = [
        actions.read ? `<button type="button" class="solid tiny" data-act="read" data-id="${esc(quest.quest_id)}">Read record</button>` : "",
        actions.pay ? `<button type="button" class="solid tiny" data-act="pay" data-id="${esc(quest.quest_id)}">Pay hunter</button>` : "",
        actions.refund ? `<button type="button" class="ghost tiny" data-act="refund" data-id="${esc(quest.quest_id)}">Refund</button>` : "",
        actions.consent ? `<button type="button" class="ghost tiny" data-act="consent" data-id="${esc(quest.quest_id)}">Consent to unwind</button>` : "",
        actions.unwind ? `<button type="button" class="ghost tiny" data-act="unwind" data-id="${esc(quest.quest_id)}">Unwind</button>` : "",
      ].join("");
      const sealed = quest.status === "SEALED" || quest.status === "PAID" ? " is-sealed" : "";
      return `<article class="quest${sealed}">
        <div class="quest-top">
          <span class="pill ${esc(String(quest.status || "").toLowerCase())}">${esc(quest.status)}</span>
          <span class="pill">${esc(quest.authority)}</span>
          ${outcome}
          <svg class="mini-seal" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="26" fill="none" stroke="currentColor" stroke-width="3"/><path fill="currentColor" d="M32 14.5 41.2 34h-5.1L32 25.2 27.9 34h-5.1z"/></svg>
        </div>
        <h3>${esc(quest.title)} <span class="kicker">#${esc(quest.quest_id)}</span></h3>
        <p class="quest-note">${esc(quest.note || "")}</p>
        <p><code>${esc(quest.spec)}</code></p>
        <p class="quest-meta">
          <span>${esc(formatGen(quest.escrow_wei))} GEN</span>
          <span>${esc(deadlineLabel(quest))}</span>
          <span>Hunter ${esc(short(quest.payee))}</span>
          <span>Steward ${esc(short(quest.sponsor))}</span>
          ${quest.last_reason ? `<span>${esc(quest.last_reason)}</span>` : ""}
          ${quest.observed_a ? `<span>${esc(quest.observed_a)} · ${esc(quest.observed_b)} · ${esc(quest.observed_c)}</span>` : ""}
        </p>
        <p class="quest-meta">
          ${source ? `<a href="${esc(source)}" target="_blank" rel="noreferrer">Contract URL</a>` : ""}
          ${page ? `<a href="${esc(page)}" target="_blank" rel="noreferrer">Public page</a>` : ""}
          ${quest.sponsor_unwind === "1" ? "<span>Steward consented</span>" : ""}
          ${quest.payee_unwind === "1" ? "<span>Hunter consented</span>" : ""}
        </p>
        <div class="quest-actions">${buttons}</div>
      </article>`;
    })
    .join("");
  setBusy(state.busy);
}

async function refreshBoard() {
  if (!isAddress(state.address)) {
    state.meta = null;
    state.quests = [];
    renderBoard();
    return;
  }
  try {
    state.meta = await readMeta(state.address);
    state.quests = await readQuests(state.address);
  } catch (error) {
    state.message = errorText(error);
    state.phase = "error";
    renderLifecycle();
  }
  renderBoard();
}

async function connectFlow(kind) {
  setBusy(true);
  try {
    if (kind === "ephemeral") {
      const account = useEphemeralAccount();
      state.phase = "submitting";
      state.message = "Asking Studionet to fund this ephemeral account…";
      renderLifecycle();
      const hash = await fundStudioAccount(account.address);
      state.phase = "accepted";
      state.message = hash
        ? "Ephemeral account funded. You can post a quest."
        : "Account ready. This network does not auto-fund.";
      if (hash) state.txHash = hash;
    } else {
      await connectInjectedWallet();
      state.phase = "accepted";
      state.message = "Wallet connected.";
    }
    renderLifecycle();
    await refreshBalance();
  } catch (error) {
    state.phase = "error";
    state.message = errorText(error);
    renderLifecycle();
  } finally {
    setBusy(false);
    renderBoard();
  }
}

async function withTx(work) {
  if (!accountAddress()) {
    state.phase = "error";
    state.message = "Connect a wallet or create an ephemeral account first.";
    renderLifecycle();
    return;
  }
  setBusy(true);
  try {
    await work();
    await refreshBoard();
    await refreshBalance();
  } catch (error) {
    state.phase = "error";
    state.message = errorText(error);
    renderLifecycle();
  } finally {
    setBusy(false);
    renderBoard();
  }
}

async function onPreview() {
  const built = renderSpec();
  if (built.error) return;
  if (!isAddress(state.address)) {
    $("specSummary").textContent = "Set a Wayseal address to ask the contract. The line above is the local spec.";
    return;
  }
  setBusy(true);
  try {
    const preview = await previewSpec(state.address, built.spec);
    if (preview?.error) {
      $("specError").textContent = String(preview.error);
      $("specSummary").textContent = "";
      return;
    }
    $("specLine").textContent = preview.spec || built.spec;
    $("specSummary").textContent = `${preview.summary || ""} ${preview.source || ""}`.trim();
  } catch (error) {
    $("specError").textContent = errorText(error);
  } finally {
    setBusy(false);
  }
}

async function onPost(event) {
  event.preventDefault();
  const built = renderSpec();
  if (built.error) return;
  const payee = $("payee").value.trim();
  if (!isAddress(payee)) {
    $("specError").textContent = "The hunter wallet must be a 0x address.";
    return;
  }
  const valueWei = parseGenToWei($("escrow").value);
  if (valueWei == null || valueWei < 10n ** 16n) {
    $("specError").textContent = "Escrow must be at least 0.01 GEN.";
    return;
  }
  const deadline = Number($("deadline").value);
  if (!Number.isInteger(deadline) || deadline < 120 || deadline > 30 * 24 * 3600) {
    $("specError").textContent = "Deadline must be between 120 seconds and 30 days.";
    return;
  }
  await withTx(async () => {
    let spec = built.spec;
    if (isAddress(state.address)) {
      const preview = await previewSpec(state.address, spec);
      if (preview?.error) throw new Error(preview.error);
      if (!safeHttpsHref(preview?.source)) throw new Error("The contract did not return a known HTTPS source.");
      spec = preview.spec || spec;
      $("specSummary").textContent = preview.summary || "";
    }
    await postQuest(
      state.address,
      {
        title: $("title").value,
        note: $("note").value,
        payee,
        deadlineSecs: deadline,
        spec,
        valueWei,
      },
      { onProgress }
    );
  });
}

async function onDeploy() {
  await withTx(async () => {
    const result = await deployWayseal({ onProgress });
    state.address = result.address;
    saveAddress(result.address);
    $("contractAddress").value = result.address;
  });
}

function useAddress() {
  const value = $("contractAddress").value.trim();
  if (!isAddress(value)) {
    state.phase = "error";
    state.message = "Paste a Wayseal contract address.";
    renderLifecycle();
    return;
  }
  state.address = value;
  saveAddress(value);
  refreshBoard();
}

async function onBoardClick(event) {
  const button = event.target.closest("[data-act]");
  if (!button) return;
  const id = button.dataset.id;
  const act = button.dataset.act;
  const calls = {
    read: () => readRecord(state.address, id, { onProgress }),
    pay: () => payQuest(state.address, id, { onProgress }),
    refund: () => refundQuest(state.address, id, { onProgress }),
    consent: () => consentUnwind(state.address, id, { onProgress }),
    unwind: () => unwindQuest(state.address, id, { onProgress }),
  };
  if (!calls[act]) return;
  await withTx(() => calls[act]());
}

function bind() {
  renderTemplates();
  $("templates").addEventListener("click", (event) => {
    const button = event.target.closest("[data-template]");
    if (button) applyTemplate(button.dataset.template);
  });
  for (const tab of document.querySelectorAll(".tab")) {
    tab.addEventListener("click", () => setAuthority(tab.dataset.authority));
  }
  for (const id of ["srRun", "srGame", "srPlayerKind", "srPlayer", "srUnder", "srCat", "raidKind", "raidRegion", "raidRealm", "raidName", "raidSlug", "raidDiff", "raidKills", "liGame", "liUser"]) {
    $(id).addEventListener("input", renderSpec);
    $(id).addEventListener("change", renderSpec);
  }
  for (const button of document.querySelectorAll("[data-deadline]")) {
    button.addEventListener("click", () => {
      $("deadline").value = button.dataset.deadline;
    });
  }
  $("questForm").addEventListener("submit", onPost);
  $("btnPreview").addEventListener("click", onPreview);
  $("btnEphemeral").addEventListener("click", () => connectFlow("ephemeral"));
  $("btnWallet").addEventListener("click", () => connectFlow("wallet"));
  $("btnDeploy").addEventListener("click", onDeploy);
  $("btnSaveAddress").addEventListener("click", useAddress);
  $("btnRefresh").addEventListener("click", () => refreshBoard());
  $("boardList").addEventListener("click", onBoardClick);
  $("btnAppeal").addEventListener("click", () => withTx(() => appealQuest(state.txHash, { onProgress })));
  $("btnFinalize").addEventListener("click", () => withTx(() => finalizeQuest(state.txHash, { onProgress })));
  $("networkSelect").addEventListener("change", async () => {
    setNetwork($("networkSelect").value);
    renderHealth(await probeNetworkHealth());
    await refreshBalance();
    await refreshBoard();
  });
}

async function init() {
  bind();
  const saved = loadSavedAddress();
  state.address = saved || deployed.address || "";
  setNetwork("studionet");
  applyTemplate("speedrun-clear");
  renderAccount();
  renderLifecycle();
  renderHealth(await probeNetworkHealth());
  await refreshBoard();
}

init();
