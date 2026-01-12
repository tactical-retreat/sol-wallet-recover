#!/usr/bin/env python3
"""Check SOL balance for a given wallet address."""

import sys
from solana.rpc.api import Client
from solders.pubkey import Pubkey

LAMPORTS_PER_SOL = 1_000_000_000

# Mainnet RPC endpoint
MAINNET_RPC = "https://api.mainnet-beta.solana.com"


def get_balance(address: str, rpc_url: str = MAINNET_RPC) -> float:
    """Get SOL balance for a wallet address.

    Args:
        address: The wallet public key as a base58 string
        rpc_url: The Solana RPC endpoint URL

    Returns:
        Balance in SOL
    """
    client = Client(rpc_url)
    pubkey = Pubkey.from_string(address)
    response = client.get_balance(pubkey)
    lamports = response.value
    return lamports / LAMPORTS_PER_SOL


def main():
    if len(sys.argv) < 2:
        print("Usage: python check_balance.py <wallet_address> [rpc_url]")
        sys.exit(1)

    address = sys.argv[1]
    rpc_url = sys.argv[2] if len(sys.argv) > 2 else MAINNET_RPC

    try:
        balance = get_balance(address, rpc_url)
        print(f"Address: {address}")
        print(f"Balance: {balance:.9f} SOL")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
