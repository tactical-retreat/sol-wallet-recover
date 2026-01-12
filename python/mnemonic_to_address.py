#!/usr/bin/env python3
"""Generate Solana wallet address from a 12-word mnemonic phrase."""

import sys
from bip_utils import (
    Bip39SeedGenerator,
    Bip44,
    Bip44Coins,
    Bip44Changes,
)


def mnemonic_to_address(mnemonic: str, account: int = 0) -> str:
    """Derive Solana wallet address from a BIP39 mnemonic.

    Uses standard Solana derivation path: m/44'/501'/account'/0'

    Args:
        mnemonic: 12 or 24 word BIP39 mnemonic phrase
        account: Account index (default 0)

    Returns:
        Solana wallet address as base58 string
    """
    # Generate seed from mnemonic (no passphrase)
    seed_generator = Bip39SeedGenerator(mnemonic)
    seed = seed_generator.Generate()

    # Derive using BIP44 path for Solana: m/44'/501'/account'/0'
    bip44_ctx = Bip44.FromSeed(seed, Bip44Coins.SOLANA)
    bip44_acc = bip44_ctx.Purpose().Coin().Account(account).Change(Bip44Changes.CHAIN_EXT)

    # Get the public key address
    address = bip44_acc.PublicKey().ToAddress()

    return address


def main():
    if len(sys.argv) < 2:
        print("Usage: python mnemonic_to_address.py '<12 or 24 word mnemonic>'")
        print("       python mnemonic_to_address.py word1 word2 word3 ... word12")
        sys.exit(1)

    # Handle mnemonic as single quoted string or multiple arguments
    if len(sys.argv) == 2:
        mnemonic = sys.argv[1]
    else:
        mnemonic = " ".join(sys.argv[1:])

    try:
        address = mnemonic_to_address(mnemonic)
        print(f"Address: {address}")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
