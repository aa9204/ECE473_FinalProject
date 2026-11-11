# WP1: on-chain verification of fills

Do the fills we built from Polymarket's Data API match what the exchange contracts recorded on Polygon?

## Method

- **Sample.** 500 transactions drawn with seed 42 from `fills.csv.gz`, stratified by market x exchange era (228 cells; v1 = fills up to 2026-04-28 11:00 UTC, the last v1 fill per Dwellir; v2 after). Each cell gets >= 1 tx and the rest is allocated in proportion to its tx count. All 1,246 of our fill rows in those tx (maker and taker, self-trades included) are checked.
- **On-chain data.** Transaction receipts from https://polygon.drpc.org (eth_getTransactionReceipt, retry with backoff, cached in `data/raw/receipts/`). OrderFilled logs from the four exchange contracts are decoded with the published ABIs (v1: makerAssetId / takerAssetId, asset id 0 = collateral; v2: explicit side and tokenId); amounts have 6 decimals; price = USDC / shares.
- **Matching.** Our maker rows are matched on tx + maker wallet + token + side against the resting-order legs, whose `taker` must be the tx's taker wallet. Our taker rows are matched on tx + wallet + token + side against the taker order's aggregate leg (the leg whose `taker` is the exchange contract), summing our taker rows for that order. Tolerances: shares 0.01 or 0.01%, price 0.001. The outcome-0 direction implied on-chain (BUY of token 0 or SELL of token 1 = +1) is compared with our dir0.

Contract addresses and event definitions used:

| contract | address | event ABI |
|---|---|---|
| CTF Exchange (v1) | `0x4bfb41d5b3570defd03c39a9a4d8de6bd8b8982e` | v1 |
| NegRisk CTF Exchange (v1) | `0xc5d563a36ae78145c45a50134d48a1215220f80a` | v1 |
| CTF Exchange V2 | `0xe111180000d2663c0091e4f400237545b87b996b` | v2 |
| NegRisk CTF Exchange V2 | `0xe2222d279d744050d28e00520010520000310f59` | v2 |

OrderFilled topic0 (keccak256 of the signature, computed here and equal to Dwellir's values): v1 `0xd0a08e8c...bfec0f6`, v2 `0xd543adfd...a84d8ee`.

## Results

**Match rate: 99.8%** of 1,246 fill rows in 500 transactions (0 receipts could not be fetched).

| status | fills | share |
|---|---|---|
| match | 1243 | 0.998 |
| size mismatch | 3 | 0.002 |

By era and role:

| era | role | fills | matched |
|---|---|---|---|
| v1 | maker | 219 | 1.000 |
| v1 | taker | 163 | 0.982 |
| v2 | maker | 527 | 1.000 |
| v2 | taker | 337 | 1.000 |

Exchange contract that emitted the matched legs:

| exchange | fills |
|---|---|
| NegRisk CTF Exchange V2 | 864 |
| NegRisk CTF Exchange (v1) | 382 |

| our era \ on-chain ABI | v1 | v2 |
|---|---|---|
| v1 | 382 | 0 |
| v2 | 0 | 864 |

- Direction: the on-chain outcome-0 direction equals our dir0 for **100.0%** of decoded rows; for taker rows 100.0%.
- Shares: median absolute difference 0.0000 for maker rows (taker rows are compared after summing per order).
- Fees recorded on-chain on decoded legs: 308.04 USDC-equivalent units; our PnL measures do not subtract fees.
- Completeness: 0 on-chain legs in the sampled tx have no row in our data.

**Size mismatches explained by fees:** 3 of 3 size mismatches are v1 taker buys where on-chain shares exceed ours by the on-chain fee x max(price, 1 - price) (to rounding). Every one has a non-zero fee, so the Data API appears to report these takers' shares net of the fee while the event reports gross shares: a fee convention, not a data error. The exact fee formula was not verified.

| row | role | era | size | chain_shares | chain_fee | price | gap | fee_x_maxp |
|---|---|---|---|---|---|---|---|---|
| 0 | taker | v1 | 5.588 | 5.610 | 0.023 | 0.960 | 0.022 | 0.022 |
| 1 | taker | v1 | 2.997 | 3.212 | 0.321 | 0.330 | 0.215 | 0.215 |
| 2 | taker | v1 | 523.648 | 569.500 | 56.950 | 0.195 | 45.852 | 45.852 |

Examples of each mismatch category (up to 2 each):

| status | tx_hash | role | wallet | side | token_id | size | price | chain_shares | chain_price | dir0 | chain_dir0 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| size mismatch | 0xe3e6a0aca6aedcf6610c770b54c6dc51c1eadf272813c4fdaaccbc65c940406d | taker | 0x27abdfc9393c72a6330a3be987da4b46c726e521 | BUY | 71580111189120292114850609854189154120022254705331619991966729170679672781736 | 5.588 | 0.960 | 5.610 | 0.960 | -1 | -1 |
| size mismatch | 0x2562acf47fc1a7ca0dd03d0d27df116a2fbd4537f5cfb667dabfd27e15ed3034 | taker | 0x765fa4c18dd7c3607cdcee7a87681747c2d51508 | BUY | 105642511003127687134891202670047674436891181993243009808678209569454066976678 | 2.997 | 0.330 | 3.212 | 0.330 | 1 | 1 |

## Sources

- Polymarket docs, Contracts (current CTF / NegRisk exchange addresses): https://docs.polymarket.com/resources/contracts
- Polymarket ctf-exchange (v1) ITrading.sol: OrderFilled / OrdersMatched: https://github.com/Polymarket/ctf-exchange/blob/main/src/exchange/interfaces/ITrading.sol
- Polymarket ctf-exchange (v1) Trading.sol: emit lines, asset id 0 = collateral: https://github.com/Polymarket/ctf-exchange/blob/main/src/exchange/mixins/Trading.sol
- Polymarket ctf-exchange-v2 README (V2 addresses), ITrading.sol, Structs.sol (Side: 0 BUY, 1 SELL), Events.sol, Trading.sol: https://github.com/Polymarket/ctf-exchange-v2
- Dwellir, Polymarket historical data (v1 addresses, v1/v2 cutover blocks, topic0 values): https://www.dwellir.com/blog/polymarket-historical-data
