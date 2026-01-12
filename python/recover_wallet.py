#!/usr/bin/env python3
"""Recover Solana wallet from partial mnemonic phrase."""

import sys
import time
import itertools
from typing import Optional
from tqdm import tqdm
from bip_utils import (
    Bip39MnemonicValidator,
    Bip39MnemonicDecoder,
    Bip39SeedGenerator,
    Bip39Languages,
    Bip44,
    Bip44Coins,
    Bip44Changes,
)
from solana.rpc.api import Client
from solders.pubkey import Pubkey

# BIP39 English wordlist and validator
_decoder = Bip39MnemonicDecoder(Bip39Languages.ENGLISH)
BIP39_WORDLIST = _decoder.m_words_list.m_idx_to_words
_validator = Bip39MnemonicValidator(Bip39Languages.ENGLISH)

LAMPORTS_PER_SOL = 1_000_000_000
MAINNET_RPC = "https://api.mainnet-beta.solana.com"


def get_candidate_words(pattern: str) -> list[str]:
    """Get candidate words matching a pattern.

    Args:
        pattern: Either a full word, 'prefix_' for partial, or '_' for any word

    Returns:
        List of matching BIP39 words
    """
    if pattern == "_":
        # Any word is possible
        return list(BIP39_WORDLIST)
    elif pattern.endswith("_"):
        # Prefix match
        prefix = pattern[:-1].lower()
        return [w for w in BIP39_WORDLIST if w.startswith(prefix)]
    else:
        # Exact word - validate it exists
        word = pattern.lower()
        if word in BIP39_WORDLIST:
            return [word]
        else:
            raise ValueError(f"'{pattern}' is not a valid BIP39 word")


def is_valid_mnemonic(words: tuple[str, ...]) -> bool:
    """Check if a mnemonic passes checksum validation."""
    mnemonic = " ".join(words)
    return _validator.IsValid(mnemonic)


def mnemonic_to_address(mnemonic: str, account: int = 0) -> str:
    """Derive Solana address from mnemonic.

    Args:
        mnemonic: BIP39 mnemonic phrase
        account: Account index in derivation path m/44'/501'/account'/0'

    Returns:
        Solana address as base58 string
    """
    seed = Bip39SeedGenerator(mnemonic).Generate()
    bip44_ctx = Bip44.FromSeed(seed, Bip44Coins.SOLANA)
    bip44_acc = bip44_ctx.Purpose().Coin().Account(account).Change(Bip44Changes.CHAIN_EXT)
    return bip44_acc.PublicKey().ToAddress()


def get_balance(address: str, rpc_url: str = MAINNET_RPC) -> float:
    """Get SOL balance for an address."""
    client = Client(rpc_url)
    pubkey = Pubkey.from_string(address)
    response = client.get_balance(pubkey)
    return response.value / LAMPORTS_PER_SOL


def recover_wallet(
    partial_mnemonic: list[str],
    target_address: Optional[str] = None,
    rpc_url: str = MAINNET_RPC,
    rate_limit: float = 1.0,
    num_addresses: int = 1,
    verbose: bool = True,
) -> Optional[tuple[str, str, int]]:
    """Recover wallet from partial mnemonic.

    Args:
        partial_mnemonic: List of 12 words/patterns (e.g., ['word', 'abc_', '_', ...])
        target_address: If provided, match against this address. Otherwise check balance.
        rpc_url: Solana RPC endpoint
        rate_limit: Seconds to wait between balance checks (default 0.1 = 10 req/sec)
        num_addresses: Number of account indices to check per mnemonic (default 1)
        verbose: Print progress information

    Returns:
        Tuple of (mnemonic, address, account_index) if found, None otherwise
    """
    if len(partial_mnemonic) != 12:
        raise ValueError(f"Expected 12 words, got {len(partial_mnemonic)}")

    # Get candidate words for each position
    candidates_per_position = []
    for i, pattern in enumerate(partial_mnemonic):
        candidates = get_candidate_words(pattern)
        candidates_per_position.append(candidates)
        if verbose:
            print(f"Position {i + 1}: '{pattern}' -> {len(candidates)} candidates")

    # Calculate total combinations
    total_combinations = 1
    for c in candidates_per_position:
        total_combinations *= len(c)

    if verbose:
        print(f"\nTotal combinations to check: {total_combinations:,}")

    # Count unknown positions
    unknown_count = sum(1 for p in partial_mnemonic if p == "_" or p.endswith("_"))
    if unknown_count > 4:
        print(f"\nWarning: {unknown_count} unknown/partial words will result in many combinations.")
        print("This may take a very long time.")

    # Generate and test combinations
    valid_checksums = 0
    combinations = itertools.product(*candidates_per_position)

    with tqdm(combinations, total=total_combinations, disable=not verbose,
              desc="Searching", unit="combo") as pbar:
        for combo in pbar:
            # First check if mnemonic is valid (checksum)
            if not is_valid_mnemonic(combo):
                continue

            valid_checksums += 1
            mnemonic = " ".join(combo)
            pbar.set_postfix(valid=valid_checksums)

            # Check each account index
            for account_idx in range(num_addresses):
                address = mnemonic_to_address(mnemonic, account_idx)

                if target_address:
                    # Match against target address
                    if address == target_address:
                        pbar.close()
                        print(f"\nFound matching mnemonic! (account index: {account_idx})")
                        return (mnemonic, address, account_idx)
                else:
                    # Check balance with rate limiting
                    try:
                        balance = get_balance(address, rpc_url)
                        if balance > 0:
                            pbar.close()
                            print(f"\nFound wallet with balance: {balance:.9f} SOL (account index: {account_idx})")
                            return (mnemonic, address, account_idx)
                    except Exception as e:
                        tqdm.write(f"Error checking balance for {address}: {e}")

                    if rate_limit > 0:
                        time.sleep(rate_limit)

    if verbose:
        print(f"\nExhausted all {total_combinations:,} combinations ({valid_checksums} had valid checksums)")
        print("No matching wallet found.")

    return None


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Recover Solana wallet from partial mnemonic",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Known words with one missing (use _ for unknown)
  python recover_wallet.py word1 word2 _ word4 word5 word6 word7 word8 word9 word10 word11 word12

  # Partial word knowledge (prefix followed by _)
  python recover_wallet.py word1 ab_ word3 word4 word5 word6 word7 word8 word9 word10 word11 word12

  # With target address (faster, no RPC calls)
  python recover_wallet.py --address ABC123... word1 word2 _ word4 ...

  # Custom RPC endpoint
  python recover_wallet.py --rpc https://my-rpc.com word1 word2 ...

  # Adjust rate limit (default 0.1s = 10 req/sec)
  python recover_wallet.py --rate-limit 0.2 word1 word2 ...

  # Check first 5 account indices per mnemonic
  python recover_wallet.py --num-addresses 5 word1 word2 ...
""",
    )
    parser.add_argument("words", nargs=12, help="12 words/patterns for the mnemonic")
    parser.add_argument("--address", "-a", help="Target address to match against")
    parser.add_argument("--rpc", default=MAINNET_RPC, help="Solana RPC endpoint")
    parser.add_argument(
        "--rate-limit", "-r", type=float, default=1.0,
        help="Seconds between balance checks (default: 0.1 = 10 req/sec)"
    )
    parser.add_argument(
        "--num-addresses", "-n", type=int, default=1,
        help="Number of account indices to check per mnemonic (default: 1)"
    )
    parser.add_argument("--quiet", "-q", action="store_true", help="Suppress progress output")

    args = parser.parse_args()

    result = recover_wallet(
        partial_mnemonic=args.words,
        target_address=args.address,
        rpc_url=args.rpc,
        rate_limit=args.rate_limit,
        num_addresses=args.num_addresses,
        verbose=not args.quiet,
    )

    if result:
        mnemonic, address, account_idx = result
        print(f"\n{'=' * 60}")
        print(f"RECOVERED WALLET")
        print(f"{'=' * 60}")
        print(f"Mnemonic:      {mnemonic}")
        print(f"Address:       {address}")
        print(f"Account Index: {account_idx}")
        print(f"Derivation:    m/44'/501'/{account_idx}'/0'")
        print(f"{'=' * 60}")
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
