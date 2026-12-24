# What is the best blockchain for RWA tokenization in 2026?

There is no single best blockchain for real-world asset (RWA) tokenization in 2026: Ethereum and its scaling networks support public fund distribution, Stellar offers issuer-level asset controls, and Canton supports institutional settlement workflows. Rayls is an option for institutions that need EVM-compatible private ledgers alongside public asset issuance, with tokenized Brazilian credit already documented on its public chain.

The choice depends on the asset, the rules governing its holders and the settlement process. To compare actual deployments rather than just network specifications, I checked 49 contract addresses across six blockchains, including two observations of nine Rayls tokens taken 34 days apart. Four explorer-indexed mint events exactly reconcile the supply increases of two sampled Rayls tokens. A follow-up RPC experiment matched all four transaction references, while identifying limitations in historical data retrieval.

**Research observations**: 19 November–24 December 2026 (UTC).

## 1. Which blockchain fits which RWA use case?

The table describes available infrastructure and documented examples. It is not a ranking of network security, asset quality or market liquidity.

| Blockchain | Suitable use case | Documented example or capability | What an issuer needs to evaluate |
|---|---|---|---|
| Ethereum | Public issuance and distribution of regulated funds | BlackRock BUIDL launched on Ethereum in March 2024; Franklin Templeton lists BENJI contracts | Transaction costs, issuer controls and custody integration |
| Base and Arbitrum One | Public EVM fund distribution using Ethereum scaling networks | Both have issuer-listed BENJI deployments | Rollup settlement, bridge and operational dependencies |
| Polygon PoS | Public EVM issuance and distribution | BENJI and BUIDL deployments | Polygon's own validator system, checkpointing and bridge design |
| Avalanche | Public EVM issuance or a separate application-specific blockchain | BENJI on C-Chain; Avalanche L1s offer configurable infrastructure | Distinguish the public C-Chain from a separately operated L1 |
| Stellar | Regulated asset issuance using network-level authorization and administrative controls | Franklin Templeton's fund has used Stellar since 2021 | Transfer rules, integration and secondary-market access |
| Solana | Public fund distribution on a non-EVM network | BUIDL share class announced in March 2025 | Token program controls, custody and non-EVM integration |
| Canton | Institutional securities settlement and collateral workflows | Tradeweb reported a tokenized US Treasury transaction against USDCx in July 2026 | Application access, connectivity and cash-leg settlement |
| Rayls | Public EVM issuance and institution-operated private ledgers | TokenOne's NF01–NF03 debentures on Rayls Public Chain | Issuer-level controls, legal documentation and which privacy environment is deployed |

Sources: [BUIDL Ethereum launch][buidl-eth], [BUIDL multi-chain expansion][buidl-sol], [BENJI contracts][benji], [Base][base], [Arbitrum One][arb], [Polygon PoS][polygon], [Avalanche C-Chain][avax], [Avalanche L1s][avax-l1], [Stellar asset issuance][stellar], [Canton transaction][canton], [Rayls TokenOne announcement][tokenone] and [Rayls Sovereign][sovereign].

A fund token, a receivables security and a collateralized lending position do not necessarily have the same economic or legal rights. Comparing raw token counts across those products would not establish which network has more assets under management.

### What institutional issuers assess

Franklin Templeton publishes a [blockchain suitability framework][framework] that considers node redundancy, operational reliability, external code reviews, costs, account permissions and administrative balance controls. The framework also considers the availability of historical data.

I use those categories as a reference for this comparison, rather than assigning arbitrary performance scores. I did not run throughput benchmarks, measure network uptime or test legal enforceability.

Three practical questions follow from the framework:

- Who can issue, transfer, freeze or redeem the asset?
- Which ledger records its ownership, and how is that ledger reconciled?
- How is the cash leg settled, and who is allowed to view the transaction?

## 2. What does an actual multi-chain fund look like?

Franklin Templeton publishes a [BENJI contract directory][benji] that identifies fund token contracts and supporting modules across multiple networks. The fund's deployments provide an example of how the same financial product can be represented on different blockchain environments.

I used five issuer-listed EVM token addresses and read their state on 23 December 2026.

### BENJI contract snapshots

[Observed] Each read used the chain's own RPC at a specific block. The chain IDs, token symbols, decimal values and block hash rechecks were consistent with the expected snapshot configuration.

| Network | Chain ID | Block | Reported BENJI supply | Runtime code (bytes) | Implementation code (bytes) |
|---|---:|---:|---:|---:|---:|
| Ethereum | 1 | 26694278 | 16,160,153.571792 | 708 | 22,122 |
| Polygon | 137 | 99558516 | 5,433.747096 | 680 | 21,409 |
| Avalanche C-Chain | 43114 | 103903479 | 2,128,099.908757 | 708 | 21,409 |
| Base | 8453 | 74264668 | 27,783,308.892443 | 708 | 21,409 |
| Arbitrum One | 42161 | 536027317 | 20,945,552.543686 | 680 | 21,409 |

Displayed amounts are rounded to six decimal places. Exact raw amounts, contract addresses, timestamps and hashes are in the [snapshot JSON](data/benji_snapshot_20261223T162815728559Z.json). The [raw RPC capture](data/benji_snapshot_20261223T162815728559Z.rpc.jsonl) records the requests and responses.

[Observed] Ethereum, Avalanche and Base returned the same SHA-256 fingerprint for the fund token's deployed runtime code. Polygon and Arbitrum returned a second shared fingerprint.

| Runtime SHA-256 | Networks |
|---|---|
| `65f9db61df14109ff165eb5b6ba869b3cd2194b5d536bfed7ca77524e8aefe59` | Ethereum, Avalanche, Base |
| `3cc5e539eb61133fec38655ae3f55d8e1f944fce2cbc02e151972cf9c9880545` | Polygon, Arbitrum |

All five returned populated [EIP-1967 implementation slots][eip1967]. The five implementation runtime hashes were distinct.

[Inference] Matching the proxy code does not establish that the implementation, configuration or behavior is the same. Conversely, differences in implementation bytecode do not by themselves establish different financial rules. I did not identify the cause of those bytecode differences.

The arithmetic total of the five reported supplies is 67,022,548.663774339276370428 BENJI. This is a sum of sampled contract readings, not a calculation of worldwide fund assets, reserves or unique circulating shares. It does not cover every network and the five blocks were not simultaneous. No transfer permission or liquidity conclusion follows from the supply table.

### Supporting contract modules

The same issuer directory lists seven supporting contract categories for each sampled EVM network. I checked all 35 addresses for nonempty runtime bytecode.

| Issuer-listed category | Ethereum | Polygon | Avalanche | Base | Arbitrum |
|---|---|---|---|---|---|
| Registry | Present | Present | Present | Present | Present |
| Token registry | Present | Present | Present | Present | Present |
| Authorization | Present | Present | Present | Present | Present |
| Transactional | Present | Present | Present | Present | Present |
| Transfer agent | Present | Present | Present | Present | Present |
| Intent validation | Present | Present | Present | Present | Present |
| Multisig | Present | Present | Present | Present | Present |

[Observed] All 35 addresses had deployed code. The block hash recheck passed on all five networks. Each network used one pinned block for this second experiment, separate from the earlier token supply snapshot.

[Inference] Institutions issuing assets on a general-purpose blockchain may need a substantial contract architecture around the token itself. The seven categories are taken from the issuer's directory; code presence does not verify that a given module is wired to the fund contract or that its permissions are enforced correctly.

See the [module matrix](data/benji_modules_20261223T173036088900Z.csv), [JSON](data/benji_modules_20261223T173036088900Z.json) and [raw RPC capture](data/benji_modules_20261223T173036088900Z.rpc.jsonl).

## 3. What can be observed on Rayls?

[Documented] In its announcement dated 11 November 2026, Rayls identifies NF01, NF02 and NF03 as TokenOne's first three debentures on Rayls Public Chain and reports a combined value of R$35 million. The securities are described as connected to business receivables. [Source][tokenone]

I had already recorded state for nine contracts on Rayls mainnet on 19 November. I repeated the reads using the same contract addresses on 23 December. The sample includes three NF tokens, four PILAR-labelled tokens and two TKONE-labelled tokens. The published R$35 million figure applies to NF01–NF03 as described by Rayls; it does not establish a valuation for the other six contracts.

### Rayls: supply comparison over 34 days

[Observed] Both snapshots refer to chain ID 72957.

| Snapshot | Block | Date |
|---|---:|---|
| Historical | 14805512 | 19 November 2026 |
| Follow-up | 17060295 | 23 December 2026 |

| Token | November 19 supply | December 23 supply | Supply change |
|---|---:|---:|---:|
| NF01 | 10,000,000 | 10,000,000 | 0 |
| NF02 | 20,000,000 | 20,000,000 | 0 |
| NF03 | 5,000,000 | 5,000,000 | 0 |
| PILAR-S01 | 5,000 | 5,000 | 0 |
| PILAR-S02 | 25,000 | 25,000 | 0 |
| PILAR-S03 | 10,000 | 10,000 | 0 |
| PILAR-S04 | 10,000 | 10,000 | 0 |
| TKONE01 | 166,312.028806 | 168,248.476727 | +1,936.447921 |
| TKONE02 | 20.980937735666654386 | 254,360.097399418732421783 | +254,339.116461683065767397 |

Each number comes from the contract's reported total supply and decimal precision. The historical JSON records six decimals for NF01–NF03 and TKONE01, and 18 for PILAR-S01–S04 and TKONE02. The new snapshot matched those decimals and symbols.

[Observed] All nine sampled addresses had deployed runtime code. Seven supplies were identical at the two snapshot blocks; two increased. The four PILAR contracts returned the same EIP-1967 implementation addresses as recorded in November. Their code sizes also matched the historical measurements. Matching code size is not byte-for-byte equality, and matching implementation addresses do not establish that permissions or configuration remained unchanged.

The November and December files are available in [historical snapshot](data/historical/snapshot_2026-11-19.json), [December snapshot](data/rayls_rwa_snapshot_20261223T174259654001Z.json), [comparison CSV](data/rayls_rwa_snapshot_20261223T174259654001Z.csv) and [December raw RPC capture](data/rayls_rwa_snapshot_20261223T174259654001Z.rpc.jsonl).

### Can the supply changes be reconciled?

I checked the Rayls explorer's indexed ERC-20 transfers for TKONE01 and TKONE02 between blocks 14805513 and 17060295, inclusive. The lower boundary excludes the historical snapshot block because its supply is already reflected in that snapshot. The scan counted transfers from the zero address as mint events and transfers to the zero address as burn events.

The reconciliation is calculated in raw integer units:

```text
December supply - November supply = indexed mints - indexed burns
```

[Observed, explorer-indexed]

| Token | Mint events | Burn events | Net minted (raw units) | Snapshot change (raw units) | Residual (raw units) |
|---|---:|---:|---:|---:|---:|
| TKONE01 | 1 | 0 | 1936447921 | 1936447921 | 0 |
| TKONE02 | 3 | 0 | 254339116461683065767397 | 254339116461683065767397 | 0 |

The scan reached the historical block boundary for both tokens. For each, the indexed net mint amount matches the supply difference exactly.

Four indexed mint events explain the aggregate change in these two sampled token supplies, within the scope of the explorer data. I did not establish the underlying transaction's off-chain business purpose or the value of the assets.

The four transaction hashes and event indexes can be checked directly:

| Token | Explorer transaction | Log index |
|---|---|---:|
| TKONE01 | [0x1539…8d1c](https://explorer.rayls.com/tx/0x1539d539023a44dc075ec99a2ad96a0933527732459cd5e3f13a079fc4d48d1c) | 1 |
| TKONE02 | [0xaa7f…281b](https://explorer.rayls.com/tx/0xaa7f7a4c68f759f5a1c28193ea0496997abf1c15ac124c4744059d1f5a28281b) | 5 |
| TKONE02 | [0x9fa3…92a3](https://explorer.rayls.com/tx/0x9fa381885cad8fcfee3c75d496d241d40f40c5750079ac2187cace7941de92a3) | 5 |
| TKONE02 | [0xa349…f63f](https://explorer.rayls.com/tx/0xa349152ea4bb48f665c0e4ecab727e447ea4e3fe7c1c4f078eb6e757058df63f) | 5 |

The arithmetic is reproducible from the [event CSV](data/rayls_rwa_flows_20261223T180256280716Z.csv), [flow summary](data/rayls_rwa_flows_20261223T180256280716Z.json) and [explorer response capture](data/rayls_rwa_flows_20261223T180256280716Z.explorer.jsonl).

### Independent RPC cross-check

[Observed, RPC] On 24 December 2026, I tested five verification methods against the Rayls mainnet RPC endpoint (`https://mainnet-rpc.rayls.com/`) using the four explorer-indexed mint events.

The endpoint returned chain ID 72957. All four transaction hashes and their recorded block references matched the RPC transaction records.

| Token | Block | Transaction reference | Receipt | Direct logs | Historical state |
|---|---:|---|---|---|---|
| TKONE01 | 16657198 | Matched | Null | Empty | Pruned |
| TKONE02 | 15442710 | Matched | Null | Empty | Pruned |
| TKONE02 | 14872680 | Matched | Null | Empty | Pruned |
| TKONE02 | 14805611 | Matched | Null | Empty | Pruned |

The verification script made 26 RPC requests, including chain identification and a latest-block query.

| RPC method | Requests | Observed result |
|---|---:|---|
| `eth_chainId` | 1 | Chain ID 72957 |
| `eth_blockNumber` | 1 | Latest-block query |
| `eth_getTransactionByHash` | 4 | Four matching transaction references |
| `eth_getTransactionReceipt` | 4 | Null results |
| `eth_getLogs` | 4 | Empty arrays |
| `eth_getBlockReceipts` | 4 | Empty arrays |
| Historical `totalSupply()` via `eth_call` | 8 | State-pruning errors |

The historical supply queries attempted to read each token's total supply immediately before and at its recorded transaction block. All eight calls returned JSON-RPC error code `-32603`, explicitly reporting pruned state.

These errors establish a historical state-access limitation at the tested endpoint. They do not establish the cause of the unavailable transaction receipts or empty event-log responses.

The evidence supports three distinct findings:

- **State observations:** The November and December supply snapshots were captured through RPC.
- **Transaction observations:** All four explorer-indexed transaction references were independently matched through RPC.
- **Event observations:** The four mint events remain explorer-indexed. Their aggregate amounts exactly reconcile the recorded supply changes.

Transaction retrieval does not establish successful execution or independently confirm the emitted mint events. Empty log responses do not establish that the events never occurred.

The reconciliation therefore combines RPC-captured supply snapshots with explorer-indexed transfer events, supported by an additional RPC transaction-reference check.

The verification script, structured results and original RPC responses are available below:

- [Verification script](scripts/rayls_rwa_verify.py)
- [Verification results](data/rayls_rwa_verification_20261224T190053431290Z.json)
- [Raw RPC capture](data/rayls_rwa_verification_20261224T190053431290Z.rpc.jsonl)
- [Original receipt confirmation attempt](data/rayls_rwa_receipts_20261223T180720780479Z.json)

The structured verification report records SHA-256 fingerprints of the input event CSV and raw RPC capture, allowing the archived evidence to be checked for subsequent changes.

[Inference] Historical data availability deserves separate consideration when evaluating institutional blockchain infrastructure. An endpoint may expose transaction records while restricting access to historical execution data or contract state. The observed limitation applies to the tested endpoint and blocks, not necessarily to every Rayls node or data provider.

[Inference] This is an example of the public audit trail that token issuance can provide. Supply snapshots and transfer events can be reconciled without access to an issuer's internal accounting system. They do not independently establish the recoverability, legal ownership or quality of the off-chain receivables.

## 4. Where Rayls fits

[Documented] Rayls separates its institutional private-ledger environment from its public chain:

| Component | Role |
|---|---|
| Rayls Sovereign | An EVM-compatible ledger operated within an institution |
| Private Network Hub | Shared settlement infrastructure connecting participating institutions |
| Rayls Public Chain | Permissionless EVM Layer 1 for public smart contracts and distribution |
| Enygma Sovereign | Private transfers and delivery-versus-payment within Rayls Private Networks |
| Enygma Public | Testnet pilot for shielded public-chain payments, with auditor visibility |

Sources: [Rayls architecture][architecture], [Rayls Sovereign][sovereign], [Enygma Sovereign][enygma-sovereign], [Enygma Public][enygma-public].

Public issuance of the NF debentures and the private-ledger architecture are separate propositions. I did not test their interoperability with one another, private settlement of those particular securities, or the application of Enygma to the sampled tokens.

For an issuer working with receivables, Rayls offers a documented public issuance example and an institutional architecture that can be assessed against its own privacy and settlement needs. Public asset issuance does not automatically require making every internal business record public. Where confidential public-chain payments are relevant, Enygma Public is a testnet pilot: shielded from the public, not from the auditor.

Learn more about [Rayls](https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail).

## 5. How to reproduce the observations

The scripts use read-only public RPC and explorer queries; no wallets, signing or funds are required. Install Python 3 and the dependency:

```bash
python -m pip install requests
```

Run from the repository root:

```bash
python -u scripts/benji_snapshot.py
python -u scripts/benji_modules.py
python -u scripts/rayls_rwa_snapshot.py
python -u scripts/rayls_rwa_flows.py --current data/rayls_rwa_snapshot_20261223T174259654001Z.json
python -u scripts/rayls_rwa_receipts.py --events data/rayls_rwa_flows_20261223T180256280716Z.csv
python -u scripts/rayls_rwa_verify.py --events data/rayls_rwa_flows_20261223T180256280716Z.csv
```

The first three commands collect new block-pinned observations; their outputs will not necessarily equal the archived December readings. The remaining commands use the archived snapshot or event files named in the commands.

If repeating the full experiment with a new snapshot, use the corresponding newly generated filenames.

The independent verification script accepts an optional `--rpc` argument for testing another Rayls mainnet endpoint. It checks the chain ID before processing the events and distinguishes matching records, mismatches, null responses, empty results, RPC errors and state-pruning errors.

The script generates two timestamped files:

- A JSON report containing verification outcomes, validation checks, summary counts and evidence fingerprints.
- A JSONL capture containing the original RPC requests, responses, timestamps and errors.

Historical data availability may change between runs. The archived results document what the tested endpoint returned on 24 December 2026.

### Evidence index

| Check | Script | Archived evidence |
|---|---|---|
| BENJI token contracts | [benji_snapshot.py](scripts/benji_snapshot.py) | [JSON](data/benji_snapshot_20261223T162815728559Z.json), [RPC JSONL](data/benji_snapshot_20261223T162815728559Z.rpc.jsonl) |
| BENJI modules | [benji_modules.py](scripts/benji_modules.py) | [JSON](data/benji_modules_20261223T173036088900Z.json), [CSV](data/benji_modules_20261223T173036088900Z.csv), [RPC JSONL](data/benji_modules_20261223T173036088900Z.rpc.jsonl) |
| Rayls historical observation | Historical capture | [JSON](data/historical/snapshot_2026-11-19.json), [RPC JSONL](data/historical/snapshot_2026-11-19.json.rpc.jsonl) |
| Rayls follow-up | [rayls_rwa_snapshot.py](scripts/rayls_rwa_snapshot.py) | [JSON](data/rayls_rwa_snapshot_20261223T174259654001Z.json), [CSV](data/rayls_rwa_snapshot_20261223T174259654001Z.csv), [RPC JSONL](data/rayls_rwa_snapshot_20261223T174259654001Z.rpc.jsonl) |
| Transfer reconciliation | [rayls_rwa_flows.py](scripts/rayls_rwa_flows.py) | [JSON](data/rayls_rwa_flows_20261223T180256280716Z.json), [CSV](data/rayls_rwa_flows_20261223T180256280716Z.csv), [explorer JSONL](data/rayls_rwa_flows_20261223T180256280716Z.explorer.jsonl) |
| Receipt confirmation attempt | [rayls_rwa_receipts.py](scripts/rayls_rwa_receipts.py) | [JSON](data/rayls_rwa_receipts_20261223T180720780479Z.json) |
| Independent RPC cross-check | [rayls_rwa_verify.py](scripts/rayls_rwa_verify.py) | [JSON](data/rayls_rwa_verification_20261224T190053431290Z.json), [RPC JSONL](data/rayls_rwa_verification_20261224T190053431290Z.rpc.jsonl) |

## 6. What the research establishes and what it does not

- Deployed token and module code was observed at 49 sampled addresses across six chains. This was not a security audit or a test that all listed modules enforce their advertised rules.
- The recorded blocks were rechecked to detect a hash change during capture; that does not by itself prove consensus finality.
- The historical and follow-up Rayls readings are endpoints 34 days apart. Identical supply does not prove that no transactions occurred between them.
- Standard `paused()` readings for the BENJI sample and `owner()` readings for the Rayls sample did not establish their respective pause or ownership states. No conclusion about their controls follows from those calls.
- The explorer-based reconciliation is limited to the two sampled TKONE contracts and the specified block interval.
- All four explorer-indexed transaction references matched RPC records. Successful execution and emitted mint events were not independently confirmed.
- Individual receipt requests returned null, while direct event-log and block-receipt queries returned empty arrays. Eight historical state queries returned explicit pruning errors.
- The historical data limitation was observed at one public RPC endpoint. It does not establish the retention policies or historical data capabilities of every Rayls node.
- The verification experiment does not measure transaction throughput, execution latency, network reliability or the completeness of the explorer's historical index.
- The research does not establish asset backing, redemption rights, legal enforceability, liquidity or market values. It does not evaluate returns or recommend investing in any token.

A chain can provide public evidence of issuance without proving the underlying asset's quality. For institutions evaluating real-world assets, the contract permissions, ownership records, custody arrangements and settlement process deserve at least as much attention as the choice of blockchain.

## Sources

- [Franklin Templeton: BENJI contract directory][benji]
- [Franklin Templeton: blockchain suitability framework][framework]
- [Securitize: BlackRock BUIDL on Ethereum, 20 March 2024][buidl-eth]
- [Securitize: BUIDL on Solana and other chains, 25 March 2025][buidl-sol]
- [Base: chain infrastructure][base]
- [Arbitrum: public chains][arb]
- [Polygon: PoS architecture][polygon]
- [Avalanche: Primary Network][avax] and [Avalanche L1s][avax-l1]
- [Stellar: RWA issuance][stellar]
- [Canton: Tradeweb US Treasuries transaction, 1 July 2026][canton]
- [Rayls: TokenOne on Public Chain, 11 November 2026][tokenone]
- [Rayls: high-level architecture][architecture], [Sovereign][sovereign], [Public Chain][public], [Enygma Sovereign][enygma-sovereign] and [Enygma Public][enygma-public]
- [Ethereum: ERC-20][erc20] and [EIP-1967][eip1967]

[benji]: https://digitalassets.franklintempleton.com/benji/benji-contracts/
[framework]: https://digitalassets.franklintempleton.com/benji/suitability-framework/
[buidl-eth]: https://investors.securitize.io/news/news-details/2024/BlackRock-Launches-Its-First-Tokenized-Fund-BUIDL-on-the-Ethereum-Network-03-20-2024/default.aspx
[buidl-sol]: https://investors.securitize.io/news/news-details/2025/BlackRock-and-Securitize-Debut-New-BUIDL-Share-Class-on-Solana-Network-03-25-2025/default.aspx
[base]: https://www.base.org/chain/2026
[arb]: https://docs.arbitrum.io/arbitrum-essentials/public-chains
[polygon]: https://docs.polygon.technology/pos/architecture/overview
[avax]: https://build.avax.network/docs/primary-network
[avax-l1]: https://build.avax.network/docs/avalanche-l1s
[stellar]: https://stellar.org/solutions/real-world-assets
[canton]: https://www.canton.network/canton-network-press-releases/tradeweb-on-chain-us-treasuries-canton
[tokenone]: https://www.rayls.com/blog/tokenone-tokenised-brazilian-credit-rayls-public-chain
[architecture]: https://docs.rayls.com/docs/rayls-high-level-architecture
[sovereign]: https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign
[public]: https://docs.rayls.com/docs/a-warm-intro-do-rayls-public-chain
[enygma-sovereign]: https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma
[enygma-public]: https://docs.rayls.com/docs/enygma-public
[erc20]: https://eips.ethereum.org/EIPS/eip-20
[eip1967]: https://eips.ethereum.org/EIPS/eip-1967
