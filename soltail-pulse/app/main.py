import asyncio
from pathlib import Path
from typing import Any, Dict, List
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)

from app.coingecko_client import CoinGeckoClient
from app.risk_engine import evaluate_token_health
from app.solana_rpc import SolanaRpcClient

STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="SolTail Pulse",
    description="Solana Long-Tail Token & Wallet Risk Copilot powered by CoinGecko Analyst API + Solana RPC",
    version="0.2.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

cg = CoinGeckoClient()
rpc = SolanaRpcClient()


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": str(exc)})


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def api_health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "project": "SolTail Pulse",
        "coingecko_plan_mode": cg.plan,
        "has_api_key": bool(cg.api_key),
        "solana_rpc_url": rpc.rpc_url,
    }


@app.get("/api/markets")
async def markets(ids: str = Query(default="solana,jupiter-exchange-solana,bonk,dogwifcoin")) -> Dict[str, Any]:
    coin_ids = [x.strip() for x in ids.split(",") if x.strip()][:15]
    coins = await cg.get_market_coins(coin_ids=coin_ids)
    return {"count": len(coins), "coins": coins}


@app.get("/api/trending")
async def trending_pools() -> Dict[str, Any]:
    raw = await cg.get_solana_trending_pools()
    pools = (raw or {}).get("data") or []
    simplified: List[Dict[str, Any]] = []
    for item in pools[:10]:
        attrs = item.get("attributes") or {}
        rels = item.get("relationships") or {}
        base_id = (((rels.get("base_token") or {}).get("data") or {}).get("id")) or ""
        mint = base_id.replace("solana_", "") if base_id.startswith("solana_") else base_id
        vol_data = attrs.get("volume_usd") or {}
        chg_data = attrs.get("price_change_percentage") or {}
        simplified.append({
            "pool_name": attrs.get("name") or "Pool",
            "mint": mint,
            "price_usd": float(attrs.get("base_token_price_usd") or 0.0),
            "liquidity_usd": float(attrs.get("reserve_in_usd") or 0.0),
            "volume_24h_usd": float(vol_data.get("h24") or 0.0),
            "price_change_24h_pct": float(chg_data.get("h24") or 0.0),
        })
    return {"count": len(simplified), "pools": simplified}


@app.get("/api/analyze/{mint}")
async def analyze_token(mint: str) -> Dict[str, Any]:
    clean_mint = mint.strip()
    if len(clean_mint) < 32:
        raise HTTPException(status_code=400, detail="Invalid Solana mint address")

    cg_data = await cg.get_solana_token_onchain(clean_mint)
    rpc_warning = ""
    supply_info = {"ui_amount": 0.0, "decimals": 0, "raw_amount": "0"}
    holders_info = {"top_n": 10, "top_holders_ui_amount": 0.0, "top_holders_share_pct": 0.0, "accounts": []}

    try:
        supply_info = await rpc.get_token_supply(clean_mint)
        holders_info = await rpc.get_top_holders(
            mint_address=clean_mint,
            supply_ui=supply_info["ui_amount"],
            top_n=10,
        )
    except Exception as rpc_exc:
        rpc_warning = f"Solana RPC throttled ({rpc_exc}); showing CoinGecko Analyst onchain/market metrics."

    health = evaluate_token_health(
        mint=clean_mint,
        cg_payload=cg_data,
        top_holders_share_pct=holders_info["top_holders_share_pct"],`n        rpc_limited=bool(rpc_warning),
    )
    if rpc_warning:
        health["signals"].append(rpc_warning)

    return {
        "health": health,
        "supply": supply_info,
        "holders": holders_info,
        "plan_mode": cg.plan,
        "rpc_warning": rpc_warning,
    }


@app.get("/api/wallet/{address}")
async def wallet_overview(address: str) -> Dict[str, Any]:
    clean_addr = address.strip()
    if len(clean_addr) < 32:
        raise HTTPException(status_code=400, detail="Invalid Solana wallet address")
    return await rpc.get_wallet_overview(clean_addr)


@app.get("/actions.json")
async def actions_json() -> Dict[str, Any]:
    return {
        "rules": [
            {"pathPattern": "/api/actions/scan", "apiPath": "/api/actions/scan"},
            {"pathPattern": "/api/actions/scan/**", "apiPath": "/api/actions/scan/**"},
        ]
    }


@app.get("/api/actions/scan")
async def action_scan_get(request: Request) -> Dict[str, Any]:
    base = str(request.base_url).rstrip("/")
    return {
        "type": "action",
        "icon": f"{base}/static/icon.svg",
        "title": "SolTail Pulse — Long-Tail Risk Scan",
        "label": "Scan Token",
        "description": "Analyze liquidity, volume turnover, and top-10 holder concentration on Solana using CoinGecko + RPC.",
        "links": {
            "actions": [
                {
                    "type": "transaction",
                    "label": "Scan Solana Mint",
                    "href": f"{base}/api/actions/scan?mint={{mint}}",
                    "parameters": [
                        {
                            "name": "mint",
                            "label": "Solana Token Mint Address",
                            "required": True,
                        }
                    ],
                }
            ]
        },
    }


@app.post("/api/actions/scan")
async def action_scan_post(mint: str = Query(default="")) -> Dict[str, Any]:
    if not mint.strip():
        raise HTTPException(status_code=400, detail="Provide a Solana token mint address")
    report = await analyze_token(mint.strip())
    h = report["health"]
    return {
        "message": f"{h['symbol']} ({h['name']}) Health Score: {h['health_score']}/100 [{h['verdict']}] | Liquidity: ${h['liquidity_usd']:,.0f} | Top-10 Holders: {h['top_holders_share_pct']}%",
        "report": h,
    }

