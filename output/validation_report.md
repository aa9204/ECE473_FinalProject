# Validation report

## 1. Row accounting

| item | count |
|---|---|
| taker_rows | 198,566 |
| all_rows | 506,581 |
| maker_rows | 308,015 |
| rows_unknown_token | 0 |
| rows_bad_price_or_size | 0 |
| markets_without_trades | 0 |
| fills_rows | 506,581 |
| self_trade_rows | 0 |
| self_trade_usdc_share | 0.0000 |

Markets in sample: 134; markets with fills: 134.

## 2. Volume reconciliation (our taker USDC / Gamma volumeNum)

10th / 50th / 90th percentile ratio: 0.41 / 0.51 / 0.62.
A stable ratio across markets is what matters. Gamma's definition of volume is not
documented precisely; a median near 1 (or near 0.5 if it counts both sides) means the
pull is complete. Markets far from the median should be re-pulled and inspected.

## 3. Price consistency (|fill p0 - public history|)

Matched 198,177 executions. Median abs diff 0.0050; 90th pct 0.0350. Large gaps point to token-mapping errors.

## 4. Tick-rule vs on-chain signing

Tick rule agrees with the on-chain taker direction on 73.8% of 198,377 executions.
This is why trades are signed from on-chain taker side, not inferred from the price feed.

## 5. Self-trading share of volume by market

Median 0.00%, 90th pct 0.00%, 99th pct 0.00%, max 0.00%. Pooled: 0.00%.

## 6. Position integrity

2.8% of wallet-market positions end with negative token inventory
(shares obtained outside the order book: splits, merges, transfers). These are kept in the
data but excluded from skill estimation.

## 7. Hand spot-checks

Open each profile, find the listed markets, and confirm direction and approximate size.

- https://polymarket.com/profile/0xc75497c019d49dbf535a3f24b36cd1742182bb99
    - 0x0bde18e0a0... dir=+1 peak_shares=5 pnl=0.28
    - 0x0d62a8571a... dir=-1 peak_shares=37 pnl=-1.02
    - 0x125d64e41a... dir=-1 peak_shares=28 pnl=-1.02
- https://polymarket.com/profile/0x6e35c41d975290b439b0f41020aa5c9acc66a3bd
    - 0x00925aafdb... dir=+1 peak_shares=49 pnl=1.76
    - 0x09e25ccabb... dir=+1 peak_shares=66 pnl=6.13
    - 0x0d62a8571a... dir=+1 peak_shares=5 pnl=-0.10
- https://polymarket.com/profile/0xa639cba9de2767193ac9652e56f79c6a9302a48f
    - 0x34fcbccbea... dir=-1 peak_shares=24 pnl=0.10
    - 0x652002aa13... dir=-1 peak_shares=477 pnl=-201.87
    - 0x690d504367... dir=-1 peak_shares=1,506 pnl=4.52
- https://polymarket.com/profile/0x15db4a1c145e5abd94531ca6754f388cb91341ee
    - 0x120b15af9f... dir=+1 peak_shares=9 pnl=-0.06
    - 0x3041c7dc3f... dir=+1 peak_shares=2 pnl=-0.02
    - 0x384fd558c8... dir=-1 peak_shares=6 pnl=-0.98
- https://polymarket.com/profile/0x6c104a31c105ab2573a42e0f178f961e4496df5c
    - 0x0bde18e0a0... dir=-1 peak_shares=130 pnl=2.99
    - 0x4808488e54... dir=+1 peak_shares=90 pnl=27.00
    - 0xba34845900... dir=+1 peak_shares=100 pnl=38.00
