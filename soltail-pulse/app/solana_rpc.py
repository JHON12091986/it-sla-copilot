import asyncio
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
import httpx

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=True)


class SolanaRpcClient:
    def __init__(self, rpc_url: str = "", ttl_seconds: int = 45) -> None:
        load_dotenv(dotenv_path=ENV_PATH, override=True)
        self.rpc_url = (rpc_url or os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")).strip()
        self.ttl_seconds = ttl_seconds
        self._cache: Dict[str, tuple[float, Any]] = {}

    def _get_cached(self, key: str) -> Optional[Any]:
        item = self._cache.get(key)
        if not item:
            return None
        expires_at, value = item
        if time.time() > expires_at:
            del self._cache[key]
            return None
        return value

    def _set_cached(self, key: str, value: Any) -> Any:
        self._cache[key] = (time.time() + self.ttl_seconds, value)
        return value

    async def _post_rpc(self, method: str, params: List[Any], retries: int = 3) -> Any:
        cache_key = f"{self.rpc_url}:{method}:{repr(params)}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params,
        }
        last_exc: Optional[Exception] = None
        async with httpx.AsyncClient(timeout=20.0) as client:
            for attempt in range(retries):
                try:
                    resp = await client.post(self.rpc_url, json=payload)
                    if resp.status_code == 429 and attempt < retries - 1:
                        await asyncio.sleep(1.2 * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    if "error" in data:
                        raise RuntimeError(str(data["error"]))
                    return self._set_cached(cache_key, data.get("result"))
                except Exception as exc:
                    last_exc = exc
                    if attempt < retries - 1:
                        await asyncio.sleep(1.0 * (attempt + 1))
                    else:
                        raise last_exc

    async def get_token_supply(self, mint_address: str) -> Dict[str, Any]:
        result = await self._post_rpc("getTokenSupply", [mint_address])
        val = (result or {}).get("value") or {}
        ui_amount = float(val.get("uiAmount") or 0.0)
        return {
            "ui_amount": ui_amount,
            "decimals": int(val.get("decimals") or 0),
            "raw_amount": str(val.get("amount") or "0"),
        }

    async def get_top_holders(self, mint_address: str, supply_ui: float, top_n: int = 10) -> Dict[str, Any]:
        result = await self._post_rpc("getTokenLargestAccounts", [mint_address])
        accounts = (result or {}).get("value") or []
        top_accounts = accounts[:top_n]
        top_sum = sum(float(a.get("uiAmount") or 0.0) for a in top_accounts)
        share_pct = (top_sum / supply_ui * 100.0) if supply_ui > 0 else 0.0
        return {
            "top_n": top_n,
            "top_holders_ui_amount": top_sum,
            "top_holders_share_pct": round(min(100.0, max(0.0, share_pct)), 2),
            "accounts": top_accounts,
        }

    async def get_wallet_overview(self, address: str) -> Dict[str, Any]:
        bal_res = await self._post_rpc("getBalance", [address])
        lamports = int((bal_res or {}).get("value") or 0)
        sol_balance = lamports / 1_000_000_000.0

        token_res = await self._post_rpc(
            "getTokenAccountsByOwner",
            [
                address,
                {"programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"},
                {"encoding": "jsonParsed"},
            ],
        )
        raw_accounts = (token_res or {}).get("value") or []
        spl_tokens: List[Dict[str, Any]] = []
        for acc in raw_accounts:
            info = ((((acc.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info")) or {}
            t_amt = info.get("tokenAmount") or {}
            ui_amt = float(t_amt.get("uiAmount") or 0.0)
            if ui_amt > 0:
                spl_tokens.append({
                    "mint": info.get("mint") or "",
                    "amount": ui_amt,
                })

        return {
            "address": address,
            "sol_balance": sol_balance,
            "spl_tokens": spl_tokens,
        }
