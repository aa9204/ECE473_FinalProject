# Extension A2 — Data Availability and Feasibility Audit (2026-12-08)

Scope: which on-chain and off-chain linkage evidence can be obtained tonight for the Extension A
wallet universe (Non-US active cohort, validation + test: 4,279 wallets), and on what terms.
Aggregate figures only; no user wallet, signer or account identifier appears in this document.
Raw and pair-level data live in `data/a2_private/` (gitignored, configured before collection).

## 1. Existing assets reused

| Asset | Use |
|---|---|
| `data/processed/corrected/phase1b.v1/nonus/executions.csv.gz` | wallet → fill `tx_hash`, timestamp (first and last fill per wallet) |
| `data/raw/receipts/` (503 receipts, s15) | OrderFilled logs only — no signer; not sufficient for control |
| `config.yaml: onchain.rpc_urls` (drpc public Polygon RPC) | transaction calldata, `eth_getCode`, historical `eth_call` |
| Extension A/B caches (`output/report_extensions/cache/`) | wallet universe, source splits, candidate pipeline |
| Raw Data-API trades | contain `name`, `pseudonym`, `bio`, profile images: **not used** (free text / images excluded by design) |

Credentials: no blockchain key was configured. A free Alchemy key was supplied by the user at
20:05 UTC and is read from `data/a2_private/api_keys.env` (gitignored); it is never printed,
logged or committed.

## 2. Priority 1 — proxy-wallet control (FEASIBLE, no key)

**Architecture** (verified from source: `Polymarket/ctf-exchange` v1 and `ctf-exchange-v2`
`Structs.sol` / `OrderStructs.sol` / `Signatures.sol`; docs `resources/contracts`,
`trading/wallets-auth`):

| Signature type | Wallet | How `signer` relates to `maker` (exchange-enforced) | Controller used |
|---|---|---|---|
| 0 EOA | externally owned account | signer == maker | the address itself |
| 1 POLY_PROXY | legacy Magic/Google proxy (Proxy Factory `0xaB45…4052`) | ECDSA(signer) and maker == CREATE2(factory, keccak(signer)) | order signer |
| 2 POLY_GNOSIS_SAFE | legacy browser-wallet Safe (Safe Factory `0xaacf…541b`) | ECDSA(signer) and maker == CREATE2(factory, keccak(abi.encode(signer))) | order signer |
| 3 POLY_1271 / deposit wallet | default for accounts from 2026-05-04 (Deposit Wallet Factory `0x0000…Cc07`) | signer == maker; ERC-1271 validation by the wallet | `owner()` at the fill block |

Consequences:
- A successful fill is contract-enforced evidence that the signer controlled the maker at that
  block (types 1/2). This is a control relationship observed at a historical timestamp.
- A signer maps to at most one Proxy and one Safe (deterministic CREATE2), so *shared* control
  across distinct trading addresses can only arise through: an EOA trading directly and through
  its own Proxy/Safe; one key controlling both a Proxy and a Safe; or a deposit-wallet owner that
  also signs for a legacy wallet or owns several deposit wallets.
- Deposit wallets support delegated session-key signers (docs `trading/session-keys`); delegated
  signers are not treated as controllers. Safe owner changes (swapOwner) do not change the
  CREATE2 address; the signer observed in each fill is used, and consistency across the first
  and last fill is checked.

**Decoding.** Exchange calldata (`matchOrders` on v2; v1 orders also arrive through two operator
fee-module wrappers `0xb768…7730` and `0xe3f1…b7b0`, verified because their transactions'
OrderFilled logs are emitted by the v1 exchanges) is scanned for Order tuples validated
structurally (address-shaped maker/signer, side ∈ {0,1}, signatureType ∈ {0,…,3}, signer == maker
for types 0/3). Unit tests: `tests/test_ext_a2_collect.py`.

**Pilot (99 wallets, stratified by cohort × pre/post deposit-wallet launch, seed 20261208):**
- 99/99 decoded and controller verified. Signature types: Safe 47, Proxy 38, EOA 8, deposit wallet 6.
- 0 controller changes between first and last fill. Deposit-wallet owner recovered at the fill
  block for 6/6.
- 0 shared controllers within the pilot (expected at this sample size).
- Throughput: 99 wallets in 18.4 s (309 RPC + 99 profile calls, 0 errors), about 320 wallets/min.
  Full universe (4,279): about 17.6k calls, about 13 min.

**Full collection (4,279 wallets, finished 20:49 UTC; `a2_full_manifest.json`, `a2_control_summary.json`):**
- Decoded and controller verified: 4,279/4,279. Inconsistent controllers: 0; controller changes
  between first and last fill: 0.
- Types: Safe 2,085; Proxy 1,489; EOA 353; deposit wallet 352 (owner recovered at the fill block
  352/352).
- Distinct controllers: 4,274. **Verified shared-control pairs: 5** (10 wallets): EOA + Safe of
  the same EOA 4; Safe + Proxy with the same signer 1. Cross-cohort: 2.
- Throughput fell from about 320 to about 8 wallets/min late in the run (public-RPC throttling,
  retried with backoff). Total about 53 min; 17.6k calls.
- Profiles: 3,892 found, 384 not found (404), 3 errors. `createdAt` present 3,891; exactly one
  account id 3,886. Shared-account-id pairs: 4, all inside the 5 control pairs.

Conclusion: verified shared control is architecturally rare (a key maps to at most one Proxy and
one Safe) and is almost entirely the "same EOA trades directly and through its Safe" case. It is
far too sparse (5 pairs) for a confirmatory benchmark (prereg power rule: 30).

## 3. Priority 2 — on-chain financial evidence (FEASIBLE WITH KEY, targeted only)

**Keyless public sources are insufficient:**

| Source | Result |
|---|---|
| drpc (configured RPC) | `eth_getLogs` limited to 100-block ranges on the free plan |
| 1rpc | 50-block ranges |
| polygon-rpc.com | disabled |
| publicnode | archive requests need a token |
| ankr | key required |
| Blockscout (polygon) | Cloudflare bot challenge |
| Etherscan V2 | key required |

With about 15M Polygon blocks per year, log scans by address are infeasible without an indexer.

**Alchemy `alchemy_getAssetTransfers`** (free key; USDC.e, native USDC, pUSD), pilot on the same
99 wallets:
- Median 979 incoming / 1,556 outgoing stablecoin transfers per wallet; 24 wallets hit the
  10-page (10k) cap. 1,056 calls, 332 rate-limit responses (retried), 31 wallets/min.
- Composition: 80.7% exchange contracts, 4.9% CTF, 1.5% fee-module wrappers, 0.3% pUSD wrapper,
  0.1% NegRisk adapter. Only 1.5% of transfers have another universe wallet as counterparty, and
  many of those can be settlement legs. Several unlabeled high-degree counterparties (about 23k and
  17k transfers) behave like infrastructure.
- Full histories for 4,279 wallets would take more than 2 h, with truncation dominated by trade
  settlement. **Decision:** collect targeted evidence only:
  - F1, initial funding: earliest 100 incoming stablecoin transfers per wallet, one call each.
  - F2, pair-directed transfers (a→b, b→a) for evaluated pairs only (verified-control positives
    and matched comparison pairs).
- Infrastructure filtering: known Polymarket contracts plus any counterparty linked to more than
  a fixed degree of universe wallets (threshold preregistered).

## 4. Priority 3 — off-chain structural metadata (FEASIBLE, no key, retrospective)

Gamma `GET /public-profile?address=` (public, no key). Kept fields: `createdAt`, `proxyWallet`
(equality flag only), `users[].id` (internal account id), `users[].creator/mod`, `verifiedBadge`,
`displayUsernamePublic`. **Dropped at read time and never stored:** `name`, `pseudonym`, `bio`,
`profileImage`, `xUsername`, and any other free text or images.

Pilot results:
- 92/99 profiles (7 return 404); all 92 have `createdAt` and exactly one account id.
- `proxyWallet` equals the queried address for 87.

Temporal availability: the endpoint returns *current* state. `createdAt` is plausibly immutable,
but historical availability cannot be established, so any use is **retrospective** and excluded
from prospective evaluation.

## 5. Not obtained / out of scope

- Full transfer histories (cost; see §3).
- Native POL gas funding: Polymarket smart wallets are relayer-paid, so the signal is low; skipped.
- Historical profile snapshots: unavailable.
- Any free-text, image, username or cross-site identity data: excluded by design.
- Real-world identity of any controller: never attempted.
