# Loop delays we can actually read

The bound is for a floating-peg PID. crvUSD, GHO, USDS, and Ethena are not
that. Below is the delay in the loop they do have, times the UST May 2022
30-minute `|beta|` (9.3e-4 /s). Detection and actuation are extra, so these
numbers are a lower bound on total loop delay.

## Sky USDS (and DAI)

The Oracle Security Module holds the next collateral price for `hop` seconds.
Sky's security page says one hour. The chainlog lists `PIP_ETH` as
[`0x81FE72B5A8d1A857d176C3E7d5Bd2679A9B85763`](https://etherscan.io/address/0x81FE72B5A8d1A857d176C3E7d5Bd2679A9B85763).
`hop()` on that address is 3600.

Sources: [chainlog](https://chainlog.sky.money/api/mainnet/active.json),
[security mechanisms](https://developers.sky.money/security/security-measures/security-mechanisms/)

`tau` at UST 30 min: `3600 * 9.3e-4 = 3.35`. Past the LTI wall. Sky is a CDP
with delayed collateral prices. A one-hour delay cannot track a run that
e-folds in 18 minutes.

## Aave GHO

GHO has no redemption-rate PID. The delay we can read is Aave v3's ETH/USD
collateral feed. Chainlink's mainnet list gives heartbeat 3600 s and a 0.5%
deviation threshold on
[`0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419`](https://etherscan.io/address/0x5f4eC3Df9cbd43714FE2740f5E3616155c5b8419).

Source: [feeds-mainnet.json](https://reference-data-directory.vercel.app/feeds-mainnet.json)
(`path=eth-usd`)

Same `tau` as Sky against that heartbeat. A fast move trips the deviation
threshold earlier. 3600 s is the number the feed promises.

## crvUSD

No row in the table. Curve's old deploy script sets `oracle_ema = 600` on
`CryptoWithStablePriceAndChainlinkFrxeth`. That is a constructor argument on
one oracle family, not the live wstETH market.

The oracle [Curve's own docs](https://docs.curve.finance/developer/crvusd/oracles/overview)
use as the example is
[`0xc1793A29609ffFF81f10139fa0A7A444c9e106Ad`](https://etherscan.io/address/0xc1793A29609ffFF81f10139fa0A7A444c9e106Ad)
(`CryptoWithStablePriceWstethN`). Calls on that address:

- `ma_exp_time()` reverts
- `TVL_MA_TIME()` = 50000 — TVL weights, not the price
- `TRICRYPTO(0)` = `0x7F86Bf177Dd4F3494b841a37e810A34dD56c829B`, `ma_time()` = 600
- `TRICRYPTO(1)` = `0xf5f5B97624542D72A9E06f04804Bf81baA15e2B4`, `ma_time()` = 601

The source says the pool prices are already EMAs. Those 600 s figures are
underneath the oracle, not a single crvUSD loop delay.

## Ethena USDe

Mint and redeem are an off-chain RFQ with a last look. The docs require the
signed order to expire at least 30 seconds out. That is a floor, not a loop
delay, so there is no `delay_s` for Ethena in the table.

Sources: [use of oracles](https://docs.ethena.fi/technical-design/use-of-oracles),
[order validity checks](https://docs.ethena.fi/technical-design/minting-usde/order-validity-checks)

sUSDe's cooldown is an exit queue for stakers, set off-chain.
