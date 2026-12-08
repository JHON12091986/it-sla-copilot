from typing import Any, Dict, List


def evaluate_token_health(
    mint: str,
    cg_payload: Dict[str, Any],
    top_holders_share_pct: float,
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
        signals.append("Very low pool liquidity (< $25k): high slippage & exit risk.")
        action_plan.append("Use strict slippage limits (<= 1-2%) and avoid large market entries.")
    elif liquidity_usd < 100_000:
        score -= 15
        signals.append("Moderate long-tail liquidity (< $100k): size trades carefully.")
        action_plan.append("Split orders into smaller tranches to reduce price impact.")
    else:
        signals.append("Healthy pool liquidity depth for a long-tail asset.")
        action_plan.append("Liquidity depth supports standard execution; still monitor pool depth.")

    if fdv_usd > 0 and liq_to_fdv_pct < 2.0:
        score -= 20
        signals.append(f"Low liquidity/FDV ratio ({liq_to_fdv_pct:.2f}%): price sensitive to whale sells.")
        action_plan.append("Watch unlock/supply overhangs and set tight risk invalidation levels.")

    if vol_24h > 0 and vol_to_liq_ratio > 8.0:
        score -= 15
        signals.append(f"High 24h volume/liquidity turnover ({vol_to_liq_ratio:.1f}x): elevated volatility.")
        action_plan.append("Avoid chasing green candles; wait for liquidity/volume stabilization.")

    if top_holders_share_pct >= 65.0:
        score -= 25
        signals.append(f"High top-10 holder concentration ({top_holders_share_pct:.1f}% onchain).")
        action_plan.append("High concentration alert: verify liquidity lock/burn and top holder wallets.")
    elif top_holders_share_pct >= 40.0:
        score -= 10
        signals.append(f"Moderate top-10 holder concentration ({top_holders_share_pct:.1f}% onchain).")
    else:
        signals.append(f"Distributed top-10 holder share ({top_holders_share_pct:.1f}% onchain).")

    if abs(chg_24h) >= 45.0:
        score -= 10
        signals.append(f"Extreme 24h price swing ({chg_24h:+.1f}%).")

    score = max(0, min(100, score))

    if score >= 75:
        verdict = "LOW / MODERATE RISK"
        recommended_action = "Proceed with disciplined position sizing and verify pool routing before execution."
    elif score >= 45:
        verdict = "ELEVATED LONG-TAIL RISK"
        recommended_action = "Reduce size, check top-10 holders onchain, and enforce strict risk limits."
    else:
        verdict = "HIGH RISK / CAUTION"
        recommended_action = "High caution advised: elevated concentration, thin liquidity, or extreme volatility."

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
        "health_score": score,
        "verdict": verdict,
        "recommended_action": recommended_action,
        "signals": signals,
        "action_plan": action_plan,
    }
