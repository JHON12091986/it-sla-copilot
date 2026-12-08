from typing import Any, Dict, List


def evaluate_token_health(
    mint: str,
    cg_payload: Dict[str, Any],
    top_holders_share_pct: float,
    rpc_limited: bool = False,
) -> Dict[str, Any]:
    attrs = ((cg_payload or {}).get("data") or {}).get("attributes") or {}

    name = attrs.get("name") or "Unknown Solana Token"
    symbol = (attrs.get("symbol") or "TKN").upper()
    price_usd = float(attrs.get("price_usd") or 0.0)
    fdv_usd = float(attrs.get("fdv_usd") or attrs.get("market_cap_usd") or 0.0)
    liquidity_usd = float(attrs.get("total_reserve_in_usd") or 0.0)

    vol_data = attrs.get("volume_usd") or {}
    vol_24h = float(vol_data.get("h24") or 0.0)

    change_data = attrs.get("price_change_percentage") or {}
    chg_1h = float(change_data.get("h1") or 0.0)
    chg_24h = float(change_data.get("h24") or 0.0)

    liq_to_fdv_pct = (liquidity_usd / fdv_usd * 100.0) if fdv_usd > 0 else 0.0
    vol_to_liq_ratio = (vol_24h / liquidity_usd) if liquidity_usd > 0 else 0.0

    score = 100
    signals: List[str] = []
    action_plan: List[str] = []

    if liquidity_usd < 25_000:
        score -= 30
        signals.append("Very thin pool liquidity (< $25k): high slippage & exit risk.")
        action_plan.append("Keep order sizes small and enforce strict slippage protection.")
    elif liquidity_usd < 100_000:
        score -= 15
        signals.append("Moderate long-tail liquidity (< $100k): watch price impact.")
        action_plan.append("Split entries/exits into tranches and verify pool depth before execution.")
    else:
        signals.append("Solid liquidity pool depth for a long-tail asset.")
        action_plan.append("Pool depth is comparatively healthy; still monitor liquidity shifts.")

    if fdv_usd > 0 and liq_to_fdv_pct < 2.0:
        score -= 20
        signals.append(f"Low liquidity/FDV ratio ({liq_to_fdv_pct:.2f}%): sensitive to supply pressure.")
        action_plan.append("Check token supply/unlock overhang and set clear invalidation levels.")

    if vol_24h > 0 and vol_to_liq_ratio > 8.0:
        score -= 15
        signals.append(f"High 24h volume/liquidity turnover ({vol_to_liq_ratio:.1f}x): elevated volatility.")
        action_plan.append("Avoid chasing sudden spikes; wait for volume-to-liquidity normalization.")

    if rpc_limited:
        signals.append("Top-10 holder concentration pending (Solana RPC rate-limited).")
        action_plan.append("Retry holder check or use a dedicated RPC endpoint for full holder concentration.")
    elif top_holders_share_pct >= 65.0:
        score -= 25
        signals.append(f"High top-10 holder concentration ({top_holders_share_pct:.1f}% onchain).")
        action_plan.append("High wallet concentration: audit top holder accounts and LP lock/burn status.")
    elif top_holders_share_pct >= 40.0:
        score -= 10
        signals.append(f"Moderate top-10 holder concentration ({top_holders_share_pct:.1f}% onchain).")
        action_plan.append("Review top holder distribution before scaling position size.")
    else:
        signals.append(f"Well-distributed top-10 holder share ({top_holders_share_pct:.1f}% onchain).")

    if abs(chg_24h) >= 45.0:
        score -= 10
        signals.append(f"Extreme 24h price swing ({chg_24h:+.1f}%).")

    score = max(0, min(100, score))

    if score >= 75:
        verdict = "LOW / MODERATE RISK"
        tier = "good"
        recommended_action = "Disciplined execution profile; verify routing and slippage before placing orders."
    elif score >= 45:
        verdict = "ELEVATED LONG-TAIL RISK"
        tier = "warn"
        recommended_action = "Proceed cautiously: size down, check top-10 holders onchain, and manage downside risk."
    else:
        verdict = "HIGH RISK / CAUTION"
        tier = "bad"
        recommended_action = "High risk profile: thin liquidity, heavy concentration, or extreme volatility detected."

    if not action_plan:
        action_plan.append("Monitor liquidity, 24h volume turnover, and holder concentration continuously.")

    return {
        "mint": mint,
        "name": name,
        "symbol": symbol,
        "price_usd": price_usd,
        "fdv_usd": fdv_usd,
        "liquidity_usd": liquidity_usd,
        "volume_24h_usd": vol_24h,
        "price_change_1h_pct": round(chg_1h, 2),
        "price_change_24h_pct": round(chg_24h, 2),
        "liquidity_to_fdv_pct": round(liq_to_fdv_pct, 2),
        "volume_to_liquidity_x": round(vol_to_liq_ratio, 2),
        "top_holders_share_pct": round(top_holders_share_pct, 2),
        "rpc_limited": rpc_limited,
        "health_score": score,
        "risk_tier": tier,
        "verdict": verdict,
        "recommended_action": recommended_action,
        "signals": signals,
        "action_plan": action_plan,
    }
