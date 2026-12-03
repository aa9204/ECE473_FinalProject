# Phase 1D real-data markout diagnostics

**Diagnostic only.** No confirmatory hypothesis was re-estimated.

The available execution tables contain transaction `p0` prices, not retained
public price-history midpoints or order-book quotes. Forward markouts here
therefore use the latest transaction in each market no earlier than the target
timestamp and are explicitly labeled transaction-price markouts.

| sample | tolerance | horizon | trade rows | markets | events | matched | missing | coverage |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| US | primary | 1h | 198,566 | 134 | 74 | 84,115 | 114,451 | 0.424 |
| US | primary | 24h | 198,566 | 134 | 74 | 134,753 | 63,813 | 0.679 |
| US | alternative | 1h | 198,566 | 134 | 74 | 112,350 | 86,216 | 0.566 |
| US | alternative | 24h | 198,566 | 134 | 74 | 155,025 | 43,541 | 0.781 |
| Non-US | primary | 1h | 334,369 | 197 | 99 | 171,703 | 162,666 | 0.514 |
| Non-US | primary | 24h | 334,369 | 197 | 99 | 258,396 | 75,973 | 0.773 |
| Non-US | alternative | 1h | 334,369 | 197 | 99 | 213,087 | 121,282 | 0.637 |
| Non-US | alternative | 24h | 334,369 | 197 | 99 | 288,091 | 46,278 | 0.862 |
| GE | primary | 1h | 101,227 | 120 | 85 | 27,860 | 73,367 | 0.275 |
| GE | primary | 24h | 101,227 | 120 | 85 | 41,176 | 60,051 | 0.407 |
| GE | alternative | 1h | 101,227 | 120 | 85 | 39,004 | 62,223 | 0.385 |
| GE | alternative | 24h | 101,227 | 120 | 85 | 53,752 | 47,475 | 0.531 |
