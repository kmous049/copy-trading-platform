"""
PUMP.FUN TRADING BOT — Solana
==============================
Signaux validés sur 221 935 tokens réels (mars 2026) :
  - bsr>=20 & growth_5s>=5.0  → 97.1% précision
  - holders>=30 & bsr>=5      → 97.3% précision
  - Clusters créateurs coordonnés → 100% graduation

Usage :
  python pumpfun_bot_main.py <HELIUS_KEY>              # mode DEMO (papier)
  python pumpfun_bot_main.py <HELIUS_KEY> --live       # mode LIVE (réel)
  python pumpfun_bot_main.py <HELIUS_KEY> --live --keypair /path/keypair.json
"""

import asyncio
import aiohttp
import json
import time
import logging
import csv
import os
import sys
import argparse
import base64
from datetime import datetime
from collections import defaultdict

import websockets

# ── solders (transaction réelle) ───────────────────────────────────────────
try:
    from solders.keypair import Keypair
    from solders.pubkey import Pubkey
    from solders.transaction import VersionedTransaction
    from solders.message import MessageV0
    from solders.instruction import Instruction, AccountMeta
    from solders.hash import Hash
    from solders.system_program import TransferParams, transfer
    import struct
    SOLDERS_OK = True
except ImportError:
    SOLDERS_OK = False

# ─────────────────────────────────────────────────────────────────────────────
#  CONSTANTES
# ─────────────────────────────────────────────────────────────────────────────
GRACE_PERIOD_S   = 15
STOP_LOSS        = 0.80       # -20%
TP1_RATIO        = 2.0        # x2
TP2_RATIO        = 5.0        # x5
TP3_RATIO        = 10.0       # x10
MAX_POSITIONS    = 10
POSITION_TIMEOUT = 300        # 5 min
COPY_MIN_SOL     = 2.0
COPY_WALLET      = "4BdKaxN8G6ka4GYtQQWk4G4dZRUTX2vQH9GcXdBREFUk"

PUMP_PROGRAM     = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"

MISE = {
    "whale":    0.20,
    "holders":  0.10,
    "combo":    0.50,
    "cluster":  1.00,
    "copy":     0.50,
    "dormant":  1.00,
}

# ── Clusters de créateurs coordonnés (100% graduation) ─────────────────────
CLUSTER_E8BR9 = frozenset({
    "E8bR9uzv8NPoVN5yoZayiGieNDgDZFwMNryXgTLCJHcY",
    "EbdZ3MofxyDD3xEkFJzAeducHhzKXFa1L7fuztpyafrE",
})
CLUSTER_B4N9 = frozenset({
    "B4N9vPYsmwc8YBk9VfC4LDgDgdELgoDs3LUfvoHhBN34",
    "AjovsBj5KjSkrBNELGFb5V6zqmXQgAZ6JaDSM3fYVthT",
    "8rQuY4ZDVLuo4BF4Yn1EwCtZCeVCXHHGrKBMUpYwiwZd",
})
CLUSTER_A9 = frozenset({
    "A9Aafvw3JJdJ6w9C4HktToCngGEyxuQrKao6aMyXaWEx",
})

# ── Wallets dormants A9 ─────────────────────────────────────────────────────
DORMANTS_A9 = frozenset({
    "GxFKBbRwyUU2FAqEwM8F6UK2hSbj3835SozpX8fjDr3x",
    "Gz662ongHjzXh7v4LutGZ7FSqhHijZGuCC2JGTwaxB3A",
    "GHECtwcPu3tD5dw9RtG66su9qonWKWRSYUkA3kahmarU",
    "CvntsY531SDpnySd9gezwUTzsErHFg5udJY53T9xijQ8",
    "H8LRDG4S7vUavfnWSd1o4uNnswnH6w3dcr8U1zqNPoMX",
    "HiGh4pLdb3vaecWxB6v2G97ud2DgV7MJBTH4JCiKdvAv",
    "6WuTYErC8DHC5SDqtWrZgD6jcvDgNrdkPXarWa8AgpUo",
    "4gwSSVxkkoTp6e4jiYuzP1oazA73eYaHRutxuZScvNnn",
    "55HFaQvGyKCC75vcSvGP9twnkttyBmXXs38LWRaw2oNp",
    "37Zd4kUDATqkmEUK87MiekXtjALsWT9qtcd2aYVYkVa9",
    "C5zFHbpWg7wYs5vPY2i4Ly13m8wRHREPfY2ChSRcpviL",
    "3nkkfo7kQoaVvw1gRDK8ZiAf1NnfYW73pNX53ieCUHn4",
    "E4sbKeZQKRKofbDWzwB3NL3MWFXTegnTYpha28Temqog",
    "HAnoxe9dASbaG88HJEkXKR5DsFpoxrff9SabSyFDnLKb",
    "33kmD45qKewLBUNgR8U4VoDfRL8cLANeDB1NdgLSR6NB",
    "Cd9BqWzNeuBYihkX1PPeZe4TW79Kf2gJ4UubvpWZ9s18",
    "Yz4CXJZJhr2BByiHjL5A33VQV1aF18AZnFRbGiDaG97",
    "62qc2CNXwrYqQScmEdiZFFAnJR262PxWEuNQtxfafNgV",
    "7VtfL8fvgNfhz17qKRMjzQEXgbdpnHHHQRh54R9jP2RJ",
    "FGA26t964AJqpjQZdwiWn576QY6Mg5rFAjjnuyk5Vauk",
    "FhzQjTyhU1z2syTPJ3rS2zyd48pkZHshhUxTQrxfY1ER",
    "Ei12sjzD5WZkYxEzjVkwyUKnycDRf7jCHC8tgSsHjXXF",
    "HEfxei73SFXkzHpNpP2Z8rZT7DKcC58mPYSTq6aBQtb4",
    "7hTckgnGnLQR6sdH7YkqFTAA7VwTfYFaZ6EhEsU3saCX",
    "GvDQq1kUrGtPa3RsSyWUauiJ9eUthYqSoozpi3F5pVJt",
    "3eUGqXHjM1pGHPfYj6ke11nELTi7hSG9ojLyDMq2Bc8W",
    "4U51VbkayVXrNDcBtofc5tM4NXo8w92ppgS3amWmqcJH",
})

log = logging.getLogger("pumpbot")

# ─────────────────────────────────────────────────────────────────────────────
#  TRANSACTION RÉELLE (solders)
# ─────────────────────────────────────────────────────────────────────────────
# Discriminants pump.fun AMM (8 premiers octets de sha256("global:buy") etc.)
BUY_DISCRIMINANT  = bytes([102, 6, 61, 18, 1, 218, 235, 234])
SELL_DISCRIMINANT = bytes([51, 230, 133, 164, 1, 127, 131, 173])

# Adresses pump.fun fixes
PUMP_FEE_ACCOUNT  = "CebN5WGQ4jvEPvsVU4EoHEpgznyZKRFYbBV2nyL8b6gL"
PUMP_GLOBAL       = "4wTV81oi5a8tximXmdyLkFALuT3bPR6e1CzMtVq3qHbf"
PUMP_EVENT_AUTH   = "Ce6TQqeHC9p8KetsN6JsjHK7UTZk7nasjjnr7XxXp9F1"
SYSTEM_PROGRAM    = "11111111111111111111111111111111"
TOKEN_PROGRAM     = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
ASSOC_TOKEN_PROG  = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJe1bx"
SYSVAR_RENT       = "SysvarRent111111111111111111111111111111111"


def _pubkey(addr: str) -> "Pubkey":
    return Pubkey.from_string(addr)


def _find_bonding_curve(mint: str) -> tuple[str, str]:
    """
    Dérive l'adresse de la bonding curve et son ATA pour le mint donné.
    PDA seeds pump.fun : ["bonding-curve", mint_pubkey]
    """
    mint_pk = _pubkey(mint)
    program  = _pubkey(PUMP_PROGRAM)
    seeds    = [b"bonding-curve", bytes(mint_pk)]
    bc, _    = Pubkey.find_program_address(seeds, program)

    # ATA de la bonding curve pour le token
    ata_seeds = [
        bytes(bc),
        bytes(_pubkey(TOKEN_PROGRAM)),
        bytes(mint_pk),
    ]
    ata, _ = Pubkey.find_program_address(ata_seeds, _pubkey(ASSOC_TOKEN_PROG))
    return str(bc), str(ata)


def build_buy_instruction(
    mint: str,
    payer: str,
    token_amount: int,    # lamports de token (avec décimales)
    max_sol_cost: int,    # lamports SOL (slippage inclus)
) -> "Instruction":
    """
    Construit l'instruction buy pump.fun.
    Layout : discriminant(8) | token_amount(u64 LE) | max_sol_cost(u64 LE)
    """
    bc, bc_ata = _find_bonding_curve(mint)
    payer_ata_seeds = [
        bytes(_pubkey(payer)),
        bytes(_pubkey(TOKEN_PROGRAM)),
        bytes(_pubkey(mint)),
    ]
    payer_ata, _ = Pubkey.find_program_address(
        payer_ata_seeds, _pubkey(ASSOC_TOKEN_PROG)
    )

    data = (
        BUY_DISCRIMINANT
        + struct.pack("<Q", token_amount)
        + struct.pack("<Q", max_sol_cost)
    )

    accounts = [
        AccountMeta(_pubkey(PUMP_GLOBAL),    is_signer=False, is_writable=False),
        AccountMeta(_pubkey(PUMP_FEE_ACCOUNT), is_signer=False, is_writable=True),
        AccountMeta(_pubkey(mint),            is_signer=False, is_writable=False),
        AccountMeta(_pubkey(bc),              is_signer=False, is_writable=True),
        AccountMeta(_pubkey(bc_ata),          is_signer=False, is_writable=True),
        AccountMeta(payer_ata,                is_signer=False, is_writable=True),
        AccountMeta(_pubkey(payer),           is_signer=True,  is_writable=True),
        AccountMeta(_pubkey(SYSTEM_PROGRAM),  is_signer=False, is_writable=False),
        AccountMeta(_pubkey(TOKEN_PROGRAM),   is_signer=False, is_writable=False),
        AccountMeta(_pubkey(SYSVAR_RENT),     is_signer=False, is_writable=False),
        AccountMeta(_pubkey(PUMP_EVENT_AUTH), is_signer=False, is_writable=False),
        AccountMeta(_pubkey(PUMP_PROGRAM),    is_signer=False, is_writable=False),
    ]

    return Instruction(_pubkey(PUMP_PROGRAM), bytes(data), accounts)


def build_sell_instruction(
    mint: str,
    payer: str,
    token_amount: int,    # lamports de token
    min_sol_output: int,  # lamports SOL minimum (slippage)
) -> "Instruction":
    """
    Construit l'instruction sell pump.fun.
    Layout : discriminant(8) | token_amount(u64 LE) | min_sol_output(u64 LE)
    """
    bc, bc_ata = _find_bonding_curve(mint)
    payer_ata_seeds = [
        bytes(_pubkey(payer)),
        bytes(_pubkey(TOKEN_PROGRAM)),
        bytes(_pubkey(mint)),
    ]
    payer_ata, _ = Pubkey.find_program_address(
        payer_ata_seeds, _pubkey(ASSOC_TOKEN_PROG)
    )

    data = (
        SELL_DISCRIMINANT
        + struct.pack("<Q", token_amount)
        + struct.pack("<Q", min_sol_output)
    )

    accounts = [
        AccountMeta(_pubkey(PUMP_GLOBAL),    is_signer=False, is_writable=False),
        AccountMeta(_pubkey(PUMP_FEE_ACCOUNT), is_signer=False, is_writable=True),
        AccountMeta(_pubkey(mint),            is_signer=False, is_writable=False),
        AccountMeta(_pubkey(bc),              is_signer=False, is_writable=True),
        AccountMeta(_pubkey(bc_ata),          is_signer=False, is_writable=True),
        AccountMeta(payer_ata,                is_signer=False, is_writable=True),
        AccountMeta(_pubkey(payer),           is_signer=True,  is_writable=True),
        AccountMeta(_pubkey(SYSTEM_PROGRAM),  is_signer=False, is_writable=False),
        AccountMeta(_pubkey(ASSOC_TOKEN_PROG), is_signer=False, is_writable=False),
        AccountMeta(_pubkey(TOKEN_PROGRAM),   is_signer=False, is_writable=False),
        AccountMeta(_pubkey(PUMP_EVENT_AUTH), is_signer=False, is_writable=False),
        AccountMeta(_pubkey(PUMP_PROGRAM),    is_signer=False, is_writable=False),
    ]

    return Instruction(_pubkey(PUMP_PROGRAM), bytes(data), accounts)


async def send_transaction(
    session: "aiohttp.ClientSession",
    helius_key: str,
    keypair: "Keypair",
    instruction: "Instruction",
    slippage_bps: int = 100,
) -> str | None:
    """
    Récupère le dernier blockhash, signe et envoie la transaction.
    Retourne la signature ou None en cas d'erreur.
    """
    rpc_url = f"https://mainnet.helius-rpc.com/?api-key={helius_key}"

    # 1. Récupérer le blockhash récent
    bh_req = {
        "jsonrpc": "2.0", "id": 1,
        "method": "getLatestBlockhash",
        "params": [{"commitment": "confirmed"}],
    }
    try:
        async with session.post(rpc_url, json=bh_req,
                                timeout=aiohttp.ClientTimeout(total=10)) as r:
            bh_data = await r.json(content_type=None)
        blockhash_str = bh_data["result"]["value"]["blockhash"]
        recent_bh = Hash.from_string(blockhash_str)
    except Exception as e:
        log.error(f"Blockhash error: {e}")
        return None

    # 2. Construire + signer la transaction
    try:
        msg = MessageV0.try_compile(
            payer=keypair.pubkey(),
            instructions=[instruction],
            address_lookup_table_accounts=[],
            recent_blockhash=recent_bh,
        )
        tx = VersionedTransaction(msg, [keypair])
        raw_tx = bytes(tx)
    except Exception as e:
        log.error(f"Build tx error: {e}")
        return None

    # 3. Envoyer
    send_req = {
        "jsonrpc": "2.0", "id": 1,
        "method": "sendTransaction",
        "params": [
            base64.b64encode(raw_tx).decode(),
            {
                "encoding": "base64",
                "skipPreflight": False,
                "preflightCommitment": "confirmed",
                "maxRetries": 3,
            },
        ],
    }
    try:
        async with session.post(rpc_url, json=send_req,
                                timeout=aiohttp.ClientTimeout(total=30)) as r:
            resp = await r.json(content_type=None)
        if "error" in resp:
            log.error(f"sendTransaction error: {resp['error']}")
            return None
        return resp.get("result")
    except Exception as e:
        log.error(f"sendTransaction exception: {e}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
#  PARSING TRANSACTION RPC
# ─────────────────────────────────────────────────────────────────────────────
def parse_pump_tx(tx: dict) -> dict | None:
    """
    Parse une transaction pump.fun depuis le RPC.
    Prix calculé depuis virtual_sol_reserves / virtual_token_reserves
    (bonding curve), avec fallback sur sol_delta.
    """
    try:
        if not tx:
            return None

        meta = tx.get("meta", {})
        logs = meta.get("logMessages", [])

        is_buy    = any("Buy"    in l for l in logs)
        is_sell   = any("Sell"   in l for l in logs)
        is_create = any("Create" in l for l in logs)

        if not (is_buy or is_sell or is_create):
            return None

        accounts = (
            tx.get("transaction", {})
              .get("message", {})
              .get("accountKeys", [])
        )
        if len(accounts) < 3:
            return None

        def _addr(a):
            return a.get("pubkey") if isinstance(a, dict) else a

        mint   = _addr(accounts[2])
        wallet = _addr(accounts[0])

        pre       = meta.get("preBalances",  [0, 0])
        post      = meta.get("postBalances", [0, 0])
        sol_delta = abs(post[0] - pre[0]) / 1e9
        block_ts  = tx.get("blockTime", int(time.time()))

        # ── Prix depuis la bonding curve (prioritaire) ──────────────────────
        # pump.fun stocke virtual_sol_reserves / virtual_token_reserves
        # dans les inner instructions ou les post-token-balances.
        # On tente d'extraire depuis postTokenBalances / innerInstructions.
        price = _extract_bc_price(meta) or (sol_delta if sol_delta > 0 else 0)

        return {
            "mint":      mint,
            "wallet":    wallet,
            "is_buy":    is_buy,
            "is_sell":   is_sell,
            "is_create": is_create,
            "sol_delta": sol_delta,
            "price":     price,
            "ts":        block_ts,
        }
    except Exception:
        return None


def _extract_bc_price(meta: dict) -> float | None:
    """
    Tente d'extraire le prix depuis les champs virtualSolReserves /
    virtualTokenReserves présents dans certaines réponses enrichies Helius,
    ou les calcule depuis les post-balances de la bonding curve.
    """
    # Champs directs (réponse enrichie Helius Enhanced API)
    vsr = meta.get("virtualSolReserves")
    vtr = meta.get("virtualTokenReserves")
    if vsr and vtr and vtr > 0:
        return vsr / vtr

    # Fallback : parcourir les innerInstructions à la recherche de données
    # encodées. Pump.fun émet un event CPI avec les réserves après chaque tx.
    for inner in meta.get("innerInstructions", []):
        for ix in inner.get("instructions", []):
            parsed = ix.get("parsed", {})
            info   = parsed.get("info", {})
            vsr2   = info.get("virtualSolReserves")
            vtr2   = info.get("virtualTokenReserves")
            if vsr2 and vtr2 and vtr2 > 0:
                return vsr2 / vtr2

    return None


# ─────────────────────────────────────────────────────────────────────────────
#  HELIUS REST API
# ─────────────────────────────────────────────────────────────────────────────
async def get_transaction(
    session: "aiohttp.ClientSession",
    sig: str,
    helius_key: str,
) -> dict | None:
    params = {
        "jsonrpc": "2.0", "id": 1,
        "method":  "getTransaction",
        "params":  [sig, {
            "encoding":                       "jsonParsed",
            "maxSupportedTransactionVersion": 0,
            "commitment":                     "confirmed",
        }],
    }
    rpc_url = f"https://mainnet.helius-rpc.com/?api-key={helius_key}"
    try:
        async with session.post(
            rpc_url, json=params,
            timeout=aiohttp.ClientTimeout(total=10),
        ) as r:
            data = await r.json(content_type=None)
            return data.get("result")
    except Exception:
        return None


async def get_token_balance(
    session: "aiohttp.ClientSession",
    helius_key: str,
    wallet: str,
    mint: str,
) -> int:
    """Retourne le solde de token (en unités entières) pour un wallet."""
    rpc_url = f"https://mainnet.helius-rpc.com/?api-key={helius_key}"
    req = {
        "jsonrpc": "2.0", "id": 1,
        "method": "getTokenAccountsByOwner",
        "params": [
            wallet,
            {"mint": mint},
            {"encoding": "jsonParsed"},
        ],
    }
    try:
        async with session.post(
            rpc_url, json=req,
            timeout=aiohttp.ClientTimeout(total=10),
        ) as r:
            data = await r.json(content_type=None)
        accounts = data.get("result", {}).get("value", [])
        if not accounts:
            return 0
        info = accounts[0]["account"]["data"]["parsed"]["info"]
        return int(info["tokenAmount"]["amount"])
    except Exception:
        return 0


# ─────────────────────────────────────────────────────────────────────────────
#  EXÉCUTEUR DE TRADES (DEMO / LIVE)
# ─────────────────────────────────────────────────────────────────────────────
class TradeExecutor:
    """
    Centralise l'exécution des ordres.
    En mode DEMO : simule sans envoyer rien.
    En mode LIVE : construit et signe via solders, envoie au RPC.
    """

    def __init__(
        self,
        live: bool,
        helius_key: str,
        keypair: "Keypair | None" = None,
        slippage_bps: int = 100,
    ):
        self.live         = live
        self.helius_key   = helius_key
        self.keypair      = keypair
        self.slippage_bps = slippage_bps

        if live and not SOLDERS_OK:
            raise RuntimeError(
                "Le mode LIVE requiert solders : pip install solders"
            )
        if live and keypair is None:
            raise RuntimeError(
                "Le mode LIVE requiert un keypair (--keypair <fichier.json>)"
            )

    async def buy(
        self,
        session: "aiohttp.ClientSession",
        mint: str,
        sol_amount: float,
        price: float,
    ) -> str | None:
        """
        Achète `sol_amount` SOL de tokens au prix estimé `price`.
        Retourne la signature ou None.
        """
        if not self.live:
            sig = f"DEMO_BUY_{mint[:8]}_{int(time.time())}"
            log.info(f"  [DEMO] BUY  {sol_amount} SOL → {mint[:14]}… sig={sig}")
            return sig

        # Calculer le montant de tokens attendu avec slippage
        token_decimals = 6
        if price <= 0:
            log.warning(f"Prix invalide pour buy ({price}), annulation")
            return None

        token_amount  = int(sol_amount / price * (10 ** token_decimals))
        lamports_sol  = int(sol_amount * 1e9)
        max_sol_cost  = int(lamports_sol * (1 + self.slippage_bps / 10_000))

        ix = build_buy_instruction(
            mint=mint,
            payer=str(self.keypair.pubkey()),
            token_amount=token_amount,
            max_sol_cost=max_sol_cost,
        )
        sig = await send_transaction(
            session, self.helius_key, self.keypair, ix, self.slippage_bps
        )
        if sig:
            log.info(f"  [LIVE] BUY  {sol_amount} SOL → {mint[:14]}… sig={sig[:20]}…")
        return sig

    async def sell(
        self,
        session: "aiohttp.ClientSession",
        mint: str,
        token_amount: int,
        price: float,
    ) -> str | None:
        """
        Vend `token_amount` tokens (unités brutes).
        Retourne la signature ou None.
        """
        if not self.live:
            sig = f"DEMO_SELL_{mint[:8]}_{int(time.time())}"
            log.info(f"  [DEMO] SELL {token_amount} tokens → {mint[:14]}… sig={sig}")
            return sig

        if price <= 0:
            log.warning(f"Prix invalide pour sell ({price}), annulation")
            return None

        expected_sol  = token_amount * price / (10 ** 6)
        lamports_sol  = int(expected_sol * 1e9)
        min_sol_out   = int(lamports_sol * (1 - self.slippage_bps / 10_000))

        ix = build_sell_instruction(
            mint=mint,
            payer=str(self.keypair.pubkey()),
            token_amount=token_amount,
            min_sol_output=min_sol_out,
        )
        sig = await send_transaction(
            session, self.helius_key, self.keypair, ix, self.slippage_bps
        )
        if sig:
            log.info(f"  [LIVE] SELL {token_amount} tokens → {mint[:14]}… sig={sig[:20]}…")
        return sig


# ─────────────────────────────────────────────────────────────────────────────
#  BOT PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────
class PumpFunBot:
    def __init__(self, helius_key: str, executor: TradeExecutor):
        self.helius_key  = helius_key
        self.executor    = executor
        self.ws_url      = f"wss://mainnet.helius-rpc.com/?api-key={helius_key}"

        self.positions:   dict[str, dict] = {}
        self.closed_pos:  list[dict]      = []
        self.token_data:  dict            = defaultdict(lambda: {
            "trades":     [],
            "buyers":     set(),
            "buy_count":  0,
            "sell_count": 0,
            "first_ts":   None,
            "creator":    None,
            "last_price": 0,
        })
        self.seen_signals: set[str] = set()
        self.stats_ts = time.time()

        self.creator_stats: dict[str, dict] = {}
        self._load_whitelist()

    # ── Whitelist ────────────────────────────────────────────────────────────
    def _load_whitelist(self, path: str = "creator_whitelist_mars2026.csv"):
        if not os.path.exists(path):
            log.warning(f"Whitelist non trouvée : {path}")
            return
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                c = row.get("creator", "").strip()
                if c:
                    self.creator_stats[c] = {
                        "success_rate": float(row.get("success_rate_train", 0)),
                        "nb_tokens":    int(row.get("nb_tokens_train", 0)),
                    }
        log.info(f"Whitelist : {len(self.creator_stats):,} créateurs chargés")

    # ── Gestion des positions ─────────────────────────────────────────────
    async def open_position(
        self,
        session: "aiohttp.ClientSession",
        mint: str,
        signal: str,
        mise_sol: float,
        price: float,
        creator: str | None = None,
    ) -> bool:
        if len(self.positions) >= MAX_POSITIONS:
            return False
        if mint in self.positions or mint in self.seen_signals:
            return False

        self.seen_signals.add(mint)

        sig = await self.executor.buy(session, mint, mise_sol, price)

        self.positions[mint] = {
            "signal":      signal,
            "mise_sol":    mise_sol,
            "entry_price": price,
            "current":     price,
            "open_ts":     time.time(),
            "creator":     creator,
            "tp1_hit":     False,
            "tp2_hit":     False,
            "buy_sig":     sig,
            "token_amount": 0,   # rempli après confirmation en mode live
        }
        log.info(
            f"📈 OPEN  | {signal:<18} | {mint[:14]}… | "
            f"{mise_sol} SOL | prix: {price:.2e} | "
            f"créateur: {str(creator)[:14] if creator else '—'}"
        )
        return True

    async def update_positions(
        self,
        session: "aiohttp.ClientSession",
        mint: str,
        new_price: float,
    ):
        if mint not in self.positions:
            return
        pos = self.positions[mint]
        pos["current"] = new_price
        elapsed = time.time() - pos["open_ts"]

        if elapsed < GRACE_PERIOD_S:
            return

        entry = pos["entry_price"]
        if entry <= 0:
            return
        ratio = new_price / entry

        reason = None
        pct    = 1.0

        if ratio >= TP3_RATIO:
            reason, pct = f"TP3 x{TP3_RATIO:.0f}", 1.0
        elif ratio >= TP2_RATIO and not pos["tp2_hit"]:
            pos["tp2_hit"] = True
            reason, pct = f"TP2 x{TP2_RATIO:.0f}", 0.30
        elif ratio >= TP1_RATIO and not pos["tp1_hit"]:
            pos["tp1_hit"] = True
            reason, pct = f"TP1 x{TP1_RATIO:.0f}", 0.30
        elif ratio <= STOP_LOSS:
            reason, pct = f"SL -{(1 - STOP_LOSS) * 100:.0f}%", 1.0
        elif elapsed >= POSITION_TIMEOUT:
            reason, pct = "Timeout", 1.0

        if reason:
            await self._close_position(session, mint, reason, ratio, pct)

    async def _close_position(
        self,
        session: "aiohttp.ClientSession",
        mint: str,
        reason: str,
        ratio: float,
        pct: float = 1.0,
    ):
        if mint not in self.positions:
            return
        pos = self.positions[mint]

        # Calculer le montant à vendre
        token_amount = pos.get("token_amount", 0)

        if self.executor.live and token_amount == 0:
            # Récupérer le solde réel en mode live
            wallet = str(self.executor.keypair.pubkey())
            token_amount = await get_token_balance(
                session, self.helius_key, wallet, mint
            )

        sell_amount = int(token_amount * pct)
        if sell_amount > 0:
            await self.executor.sell(
                session, mint, sell_amount, pos["current"]
            )

        # Fermer complètement seulement si vente totale
        if pct >= 1.0:
            pos = self.positions.pop(mint)
        else:
            pos = self.positions[mint]

        pnl_pct = (ratio - 1) * 100
        elapsed = time.time() - pos["open_ts"]

        record = {
            "ts":         datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "mint":       mint,
            "signal":     pos["signal"],
            "mise_sol":   pos["mise_sol"],
            "entry":      pos["entry_price"],
            "exit":       pos["current"],
            "ratio":      round(ratio, 4),
            "pnl_pct":    round(pnl_pct, 2),
            "reason":     reason,
            "duration_s": round(elapsed),
            "creator":    pos.get("creator", ""),
            "mode":       "LIVE" if self.executor.live else "DEMO",
        }
        self.closed_pos.append(record)

        emoji = "✅" if pnl_pct > 0 else "❌"
        log.info(
            f"{emoji} CLOSE | {pos['signal']:<18} | "
            f"{mint[:14]}… | {reason:<14} | "
            f"x{ratio:.3f} | {pnl_pct:+.1f}% | {elapsed:.0f}s"
        )
        self._save_position(record)

    def _save_position(self, record: dict):
        path = "positions.csv"
        file_exists = os.path.exists(path)
        with open(path, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=record.keys())
            if not file_exists:
                writer.writeheader()
            writer.writerow(record)

    # ── Calcul des features / signaux ─────────────────────────────────────
    def compute_features(self, mint: str, now: float) -> dict | None:
        d = self.token_data[mint]
        if not d["first_ts"]:
            return None

        trades = d["trades"]
        t30 = [t for t in trades if t["ts"] - d["first_ts"] <= 30]
        t5  = [t for t in trades if t["ts"] - d["first_ts"] <= 5]
        if not t30:
            return None

        buy_30  = sum(1 for t in t30 if t["is_buy"])
        sell_30 = sum(1 for t in t30 if not t["is_buy"])
        holders = len({t["wallet"] for t in t30 if t["is_buy"]})
        bsr     = buy_30 / max(sell_30, 1)

        p5 = [t["price"] for t in t5 if t["price"] > 0]
        growth_5s = (p5[-1] / p5[0]) if len(p5) >= 2 else 1.0

        return {
            "bsr":        bsr,
            "holders":    holders,
            "growth_5s":  growth_5s,
            "trades_30s": len(t30),
            "elapsed":    now - d["first_ts"],
        }

    def evaluate_signals(
        self, mint: str, features: dict | None, creator: str | None = None
    ) -> tuple[str, float] | None:
        if not features:
            return None

        bsr       = features["bsr"]
        growth_5s = features["growth_5s"]
        holders   = features["holders"]

        # 1. Whale — 97.1% précision
        if bsr >= 20 and growth_5s >= 5.0:
            return "whale", MISE["whale"]

        # 2. Holders — 97.3% précision
        if holders >= 30 and bsr >= 5:
            return "holders", MISE["holders"]

        # 3. Combo créateur whitelist + momentum
        if creator and creator in self.creator_stats:
            s = self.creator_stats[creator]
            if (
                s["success_rate"] >= 0.60
                and s["nb_tokens"]    >= 2
                and bsr               >= 10
                and growth_5s         >= 1.5
            ):
                return "combo", MISE["combo"]

        return None

    # ── Traitement des messages entrants ─────────────────────────────────
    async def on_new_trade(
        self, session: "aiohttp.ClientSession", parsed: dict
    ):
        mint   = parsed["mint"]
        wallet = parsed["wallet"]
        is_buy = parsed["is_buy"]
        price  = parsed["price"]
        ts     = parsed["ts"]

        d = self.token_data[mint]

        if d["first_ts"] is None:
            d["first_ts"] = ts
            d["creator"]  = wallet if parsed.get("is_create") else None

        d["trades"].append({
            "ts":     ts,
            "wallet": wallet,
            "is_buy": is_buy,
            "price":  price,
        })
        if is_buy:
            d["buy_count"] += 1
            d["buyers"].add(wallet)
        else:
            d["sell_count"] += 1
        d["last_price"] = price

        # Mettre à jour les positions existantes
        if mint in self.positions:
            await self.update_positions(session, mint, price)

        if mint in self.seen_signals:
            return

        features = self.compute_features(mint, ts)
        creator  = d.get("creator")

        # ── Signaux cluster (dès la création) ──────────────────────────
        if parsed.get("is_create") and creator:
            if creator in CLUSTER_E8BR9:
                await self.open_position(
                    session, mint, "cluster_e8br9", MISE["cluster"], price, creator
                )
                return
            if creator in CLUSTER_B4N9:
                await self.open_position(
                    session, mint, "cluster_b4n9", MISE["cluster"], price, creator
                )
                return
            if creator in CLUSTER_A9:
                await self.open_position(
                    session, mint, "cluster_a9", MISE["cluster"], price, creator
                )
                return

        # ── Signal wallet dormant ───────────────────────────────────────
        if wallet in DORMANTS_A9 and parsed.get("is_create"):
            await self.open_position(
                session, mint, "dormant_a9", MISE["dormant"], price, wallet
            )
            return

        # ── Signal copy wallet ──────────────────────────────────────────
        if (
            wallet == COPY_WALLET
            and is_buy
            and parsed["sol_delta"] >= COPY_MIN_SOL
        ):
            await self.open_position(
                session, mint, "copy_4bdkax", MISE["copy"], price, creator
            )
            return

        # ── Signaux basés sur les features ──────────────────────────────
        result = self.evaluate_signals(mint, features, creator)
        if result:
            signal, mise = result
            await self.open_position(session, mint, signal, mise, price, creator)

    # ── Stats périodiques ─────────────────────────────────────────────────
    def print_stats(self):
        now = time.time()
        if now - self.stats_ts < 60:
            return
        self.stats_ts = now

        n = len(self.closed_pos)
        if n == 0:
            log.info(
                f"📊 STATS | 0 trades | {len(self.positions)} positions ouvertes"
            )
            return

        wins    = sum(1 for p in self.closed_pos if p["pnl_pct"] > 0)
        pnl_sol = sum(p["pnl_pct"] * p["mise_sol"] / 100 for p in self.closed_pos)

        log.info(
            f"📊 STATS | {n} trades | "
            f"Win: {wins} ({wins / n:.0%}) | "
            f"PnL: {pnl_sol:+.3f} SOL | "
            f"Open: {len(self.positions)}/{MAX_POSITIONS}"
        )

    # ── WebSocket ────────────────────────────────────────────────────────
    async def _subscribe(self, ws):
        sub = {
            "jsonrpc": "2.0", "id": 1,
            "method":  "logsSubscribe",
            "params":  [
                {"mentions": [PUMP_PROGRAM]},
                {"commitment": "confirmed"},
            ],
        }
        await ws.send(json.dumps(sub))
        log.info("✅ Abonné aux logs pump.fun")

    async def _handle_message(
        self, session: "aiohttp.ClientSession", msg: str
    ):
        try:
            data   = json.loads(msg)
            result = data.get("params", {}).get("result", {})
            value  = result.get("value", {})

            sig = value.get("signature")
            if not sig:
                return

            tx = await get_transaction(session, sig, self.helius_key)
            if not tx:
                return

            parsed = parse_pump_tx(tx)
            if parsed:
                await self.on_new_trade(session, parsed)

        except Exception as e:
            log.debug(f"Erreur message: {e}")

    async def run(self):
        mode_str = "LIVE 🔴" if self.executor.live else "DEMO 🟡"
        log.info("=" * 60)
        log.info(f"  PUMP.FUN BOT — {mode_str}")
        log.info(f"  Positions max    : {MAX_POSITIONS}")
        log.info(f"  Grace period     : {GRACE_PERIOD_S}s")
        log.info(f"  TP               : x{TP1_RATIO} / x{TP2_RATIO} / x{TP3_RATIO}")
        log.info(f"  SL               : -{(1 - STOP_LOSS) * 100:.0f}%")
        log.info(f"  Clusters actifs  : E8bR9 + B4N9/Ajovs + A9Aafvw3")
        log.info(f"  Dormants A9      : {len(DORMANTS_A9)} wallets")
        log.info(f"  Copy wallet      : {COPY_WALLET[:14]}…")
        log.info("=" * 60)

        connector = aiohttp.TCPConnector(limit=20)
        async with aiohttp.ClientSession(connector=connector) as session:
            retry_delay = 5
            while True:
                try:
                    async with websockets.connect(
                        self.ws_url,
                        ping_interval=20,
                        ping_timeout=10,
                        max_size=10_000_000,
                        open_timeout=30,
                    ) as ws:
                        await self._subscribe(ws)
                        log.info("🔌 WebSocket connecté")
                        retry_delay = 5   # reset après connexion réussie

                        async for msg in ws:
                            await self._handle_message(session, msg)
                            self.print_stats()

                except websockets.exceptions.ConnectionClosedOK:
                    log.warning("WebSocket fermé proprement — reconnexion…")
                except websockets.exceptions.ConnectionClosedError as e:
                    log.warning(f"WebSocket fermé avec erreur ({e}) — reconnexion…")
                except asyncio.TimeoutError:
                    log.warning("WebSocket timeout — reconnexion…")
                except Exception as e:
                    log.error(f"Erreur WebSocket: {type(e).__name__}: {e}")

                log.info(f"  Attente {retry_delay}s avant reconnexion…")
                await asyncio.sleep(retry_delay)
                retry_delay = min(retry_delay * 2, 60)   # backoff exponentiel plafonné à 60s


# ─────────────────────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
def load_keypair(path: str) -> "Keypair":
    """Charge un keypair depuis un fichier JSON (tableau d'octets Solana)."""
    if not SOLDERS_OK:
        raise RuntimeError("solders non installé : pip install solders")
    with open(path) as f:
        raw = json.load(f)
    secret = bytes(raw[:32]) if len(raw) == 64 else bytes(raw)
    return Keypair.from_seed(secret)


def main():
    parser = argparse.ArgumentParser(
        description="Pump.fun Trading Bot — Solana"
    )
    parser.add_argument(
        "helius_key",
        help="Clé API Helius (https://helius.dev)",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        default=False,
        help="Mode LIVE : exécute de vraies transactions (défaut: DEMO)",
    )
    parser.add_argument(
        "--keypair",
        default=None,
        help="Chemin vers le fichier keypair JSON Solana (requis en mode --live)",
    )
    parser.add_argument(
        "--slippage",
        type=int,
        default=100,
        help="Slippage en bps (défaut: 100 = 1%%)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler("bot.log"),
        ],
    )

    keypair = None
    if args.live:
        if not args.keypair:
            parser.error("--keypair requis avec --live")
        keypair = load_keypair(args.keypair)
        log.warning("⚠️  MODE LIVE ACTIVÉ — transactions réelles sur mainnet")
    else:
        log.info("🟡 Mode DEMO — aucune transaction réelle")

    executor = TradeExecutor(
        live=args.live,
        helius_key=args.helius_key,
        keypair=keypair,
        slippage_bps=args.slippage,
    )
    bot = PumpFunBot(helius_key=args.helius_key, executor=executor)
    asyncio.run(bot.run())


if __name__ == "__main__":
    main()
