# tajump-data

Who moved the price: a few big orders, or many small ones?

This repository reads every trade on 19 Binance USDT perpetual futures and writes down, for each 15 minutes, how many dollars big, middle and small market orders bought and sold. The [3D chart on TaJump](https://tajump.pages.dev/?3d) draws these numbers.

한국어 설명은 [아래](#한국어)에 있습니다.

## Files

`cells/2026-12/2026-12-26.csv` is one day, UTC. Each coin has 96 lines, one per 15 minutes.

| column | meaning |
| --- | --- |
| `coin`, `utc` | the coin, and when the 15 minutes began |
| `big_buy`, `big_sell` | dollars bought and sold by big market orders |
| `mid_buy`, `mid_sell` | the same for orders in between |
| `small_buy`, `small_sell` | the same for small ones |
| `price` | last traded price |
| `trades` | lines in Binance's trade file |

The chart reads one small JSON per coin, for example `who-BTC.json`. The [page of this repository](https://snichesstv-art.github.io/tajump-data/) lists them all.

A new day is added once Binance has posted it, normally between 07:00 and 10:00 UTC.

`bots.json` is something else: the paper trades of the two bots that [TaJump](https://tajump.pages.dev/) shows, from 1 November 2026. They are worked out from the bots' rules and Binance's prices; no real money is behind them. Each trade has its entry, stop, target, reason, and its result after fees, slippage and funding. TaJump follows the open ones with live prices.

`paper.json` holds eight paper trading accounts, $1,000 each, with a record from 1 November 2026: two bots, and four ways to react to a run of losses. Everything before 29 December 2026, 22:00 Korean time was worked out afterwards from past prices; from then on it is counted as it happens. No real money here either. The copy here is a spare one. TaJump reads the newer file on the `live` branch first.

## How the orders are told apart

1. Trades that happened in the same millisecond on the same side are taken as one market order, and their dollars are added up.
2. An order is big from the amount given in [`coins.json`](coins.json): $100,000 for BTC, $2,000 for TRX. From July to December 2026 big orders made up between a third (TAO) and three quarters (TRX) of each coin's trading.
3. An order is small below a tenth of that amount.

Binance does not say who placed an order. A large trader who splits an order into pieces is counted as small.

`count.py` does the counting and `build.py` writes the JSON. Both need nothing but Python 3.

## Gaps

Binance's own files miss the trades from about 00:02:45 to 00:30:05 UTC on 27 October 2026, for every coin. Those minutes are missing here too.

The hourly totals were compared with Binance's own hourly candles for July to December 2026. They agree to within 1% in every other hour except one (DOGE, 7 October, 01:00 UTC, 2.3% more here).

## 한국어

바이낸스 USDT 무기한 선물 19종목의 체결을 하나하나 읽어, 15분마다 큰 주문과 작은 주문이 각각 몇 달러를 사고팔았는지 적어 두는 곳입니다. [TaJump의 3D 차트](https://tajump.pages.dev/?3d)가 이 숫자를 그립니다.

- 같은 0.001초에 같은 쪽으로 이어진 체결은 시장가 주문 하나로 보고 금액을 더합니다.
- 그 금액이 `coins.json`에 적힌 기준 이상이면 큰손, 기준의 10분의 1 미만이면 개미, 나머지는 중간입니다. 비트코인은 10만 달러 이상과 1만 달러 미만입니다.
- 거래소는 누구의 주문인지 알려 주지 않습니다. 큰손이 주문을 잘게 나눠 내면 개미 쪽에 섞입니다.
- 시각은 모두 세계표준시(UTC)라서 한국 시각은 아홉 시간을 더하면 됩니다. 새 하루치는 보통 한국 시각 오후 4시에서 7시 사이에 더해집니다.
- `bots.json`은 [TaJump](https://tajump.pages.dev/)에 나오는 봇 둘이 2026년 11월 1일부터 한 가상 매매입니다. 봇의 규칙을 바이낸스 시세에 그대로 넣어 셈한 것이고 실제 돈은 없습니다. 들어간 값, 손절, 익절, 들어간 까닭, 수수료와 미끄러짐과 펀딩비를 뺀 결과가 적혀 있습니다.
- `paper.json`은 1,000달러씩으로 시작한 가상 매매 지갑 여덟 개의 2026년 11월 1일부터의 기록입니다. 봇 둘을, 손실이 이어질 때 맞서는 방식 네 가지로 나누어 굴립니다. 2026년 12월 29일 22시(한국 시각) 앞은 지난 시세로 나중에 계산했고, 그 뒤는 그때그때 셉니다. 여기에도 실제 돈은 없습니다. 이곳의 파일은 예비이고, TaJump는 `live` 가지의 새 파일을 먼저 읽습니다.
- 2026년 10월 27일 한국 시각 오전 9시 2분부터 9시 30분까지는 바이낸스 파일에 체결이 빠져 있어서 여기에도 없습니다.

The data comes from [Binance's public archive](https://data.binance.vision/). This project has nothing to do with Binance, and nothing here is investment advice.
