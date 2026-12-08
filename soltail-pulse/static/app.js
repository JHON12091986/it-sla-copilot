const fmtUsd = (n) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: n < 1 ? 6 : 2 }).format(Number(n || 0));

async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    const badge = document.getElementById("planBadge");
    badge.textContent = `COINGECKO: ${data.coingecko_plan_mode.toUpperCase()}${data.has_api_key ? " (KEY)" : " (DEMO)"}`;
  } catch (_) {}
}

async function connectPhantom() {
  const provider = window.solana && window.solana.isPhantom ? window.solana : null;
  if (!provider) {
    alert("Phantom Wallet not detected in this browser.");
    return;
  }
  try {
    const resp = await provider.connect();
    const pubkey = resp.publicKey.toString();
    document.getElementById("connectPhantomBtn").textContent = `${pubkey.slice(0, 4)}...${pubkey.slice(-4)}`;
    document.getElementById("walletInput").value = pubkey;
    await inspectWallet();
  } catch (err) {
    console.error(err);
  }
}

async function analyzeToken(customMint) {
  const input = document.getElementById("mintInput");
  const mint = (customMint || input.value || "").trim();
  if (customMint) input.value = customMint;
  const box = document.getElementById("tokenResult");
  if (!mint) return;

  box.classList.remove("empty");
  box.innerHTML = "Analyzing CoinGecko onchain telemetry + Solana RPC holders...";

  try {
    const res = await fetch(`/api/analyze/${encodeURIComponent(mint)}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Analysis error");

    const h = data.health;
    const signalsHtml = (h.signals || []).map((s) => `<li>${s}</li>`).join("");

    box.innerHTML = `
      <div><strong>${h.name} (${h.symbol})</strong> — <span style="color:#14f195">${h.verdict}</span></div>
      <div class="metrics-grid">
        <div class="metric"><div class="label">Health Score</div><div class="val">${h.health_score} / 100</div></div>
        <div class="metric"><div class="label">Price (USD)</div><div class="val">${fmtUsd(h.price_usd)}</div></div>
        <div class="metric"><div class="label">Liquidity</div><div class="val">${fmtUsd(h.liquidity_usd)}</div></div>
        <div class="metric"><div class="label">24h Volume</div><div class="val">${fmtUsd(h.volume_24h_usd)}</div></div>
        <div class="metric"><div class="label">Liq / FDV</div><div class="val">${h.liquidity_to_fdv_pct}%</div></div>
        <div class="metric"><div class="label">Top-10 Holders</div><div class="val">${h.top_holders_share_pct}%</div></div>
      </div>
      <div><strong>Risk & Market Signals:</strong><ul class="signals">${signalsHtml}</ul></div>
    `;
  } catch (err) {
    box.innerHTML = `<span style="color:#ef4444">Error: ${err.message}</span>`;
  }
}

async function inspectWallet() {
  const addr = (document.getElementById("walletInput").value || "").trim();
  const box = document.getElementById("walletResult");
  if (!addr) return;

  box.classList.remove("empty");
  box.innerHTML = "Querying Solana mainnet RPC...";

  try {
    const res = await fetch(`/api/wallet/${encodeURIComponent(addr)}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Wallet error");

    box.innerHTML = `
      <div class="metrics-grid">
        <div class="metric"><div class="label">SOL Balance</div><div class="val">${data.sol_balance} SOL</div></div>
        <div class="metric"><div class="label">Active SPL Tokens</div><div class="val">${data.active_token_accounts}</div></div>
      </div>
      <div class="hint">Top SPL token mints held: ${(data.top_tokens || []).slice(0, 5).map((t) => `${t.mint.slice(0, 6)}... (${t.amount})`).join(", ") || "None"}</div>
    `;
  } catch (err) {
    box.innerHTML = `<span style="color:#ef4444">Error: ${err.message}</span>`;
  }
}

async function loadTrending() {
  const container = document.getElementById("trendingList");
  container.innerHTML = "Loading trending Solana pools...";
  try {
    const res = await fetch("/api/trending");
    const data = await res.json();
    const pools = data.pools || [];
    if (!pools.length) {
      container.innerHTML = "No pools returned right now.";
      return;
    }
    container.innerHTML = pools
      .map(
        (p) => `
      <div class="pool-item">
        <div><strong>${p.pool_name}</strong></div>
        <div class="hint">Price: ${fmtUsd(p.price_usd)} • 24h: ${Number(p.price_change_24h_pct || 0).toFixed(2)}%</div>
        <div class="hint">Liq: ${fmtUsd(p.liquidity_usd)} • Vol 24h: ${fmtUsd(p.volume_24h_usd)}</div>
        ${p.mint ? `<button class="btn btn-secondary" onclick="analyzeToken('${p.mint}')">Scan Mint</button>` : ""}
      </div>
    `
      )
      .join("");
  } catch (err) {
    container.innerHTML = `<span style="color:#ef4444">Failed to load trending pools: ${err.message}</span>`;
  }
}

document.getElementById("connectPhantomBtn").addEventListener("click", connectPhantom);
document.getElementById("scanMintBtn").addEventListener("click", () => analyzeToken());
document.getElementById("scanWalletBtn").addEventListener("click", inspectWallet);
document.getElementById("refreshTrendingBtn").addEventListener("click", loadTrending);

loadHealth();
loadTrending();
