"""Count Binance USDT-M futures trades into 15-minute cells, split by order size.

    python3 count.py            fetch and count every day that is still missing
    python3 count.py 2026-12-26 the same, but only up to that day (UTC)

Only the Python standard library is needed. One day of trades becomes one CSV:
cells/2026-12/2026-12-26.csv. See README.md for what the columns mean.
"""
import concurrent.futures, csv, datetime as dt, hashlib, io, json, os, sys, time, urllib.error, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.environ.get('TRADES_FROM', 'https://data.binance.vision/data/futures/um/daily/aggTrades/')
HEAD = ['coin', 'utc', 'big_buy', 'big_sell', 'mid_buy', 'mid_sell', 'small_buy', 'small_sell', 'price', 'trades']
STEP, CELLS = 15 * 60 * 1000, 96


def config():
    with open(os.path.join(HERE, 'coins.json'), encoding='utf-8') as f:
        return json.load(f)


def path(day):
    return os.path.join(HERE, 'cells', day[:7], day + '.csv')


def count(lines, day, big):
    """lines: the trade file, line by line (bytes). Returns 96 rows of [six dollar sums, last price, trades].

    Trades that share the same millisecond and the same side came from one market order,
    so they are added up first. The size of that order decides who it belongs to:
    big (>= big dollars), small (< a tenth of that) or in between.
    """
    t0 = int(dt.datetime.fromisoformat(day + 'T00:00:00+00:00').timestamp()) * 1000
    small = big / 10
    out = [[0.0] * 6 for _ in range(CELLS)]
    price, trades = [''] * CELLS, [0] * CELLS
    first = last = p = None
    n = k = at = 0
    when = side = None
    usd = 0.0

    def close():
        nonlocal at
        t = int(when) - t0
        assert at <= t < 86400000, (day, t)
        at = t
        i = t // STEP
        out[i][(0 if usd >= big else 4 if usd < small else 2) + (side[0] == 116)] += usd      # 116 = 't': the buyer was the maker, so it was a market sell
        price[i] = p
        trades[i] += k

    for line in lines:
        f = line.split(b',')
        if f[5] == when and f[6] == side:
            usd += float(f[1]) * float(f[2])
            p = f[1]
            k += 1
        else:
            if when is None and f[0][:3].lower() == b'agg':      # header line
                continue
            if when is not None:
                close()
            else:
                first = f[0]
            when, side, p = f[5], f[6], f[1]
            usd = float(f[1]) * float(f[2])
            k = 1
        last = f[0]
        n += 1
    close()
    assert int(last) - int(first) + 1 == n, (day, 'trade ids are not in one run', first, last, n)
    return [[round(x) for x in out[i]] + [clean(price[i]), trades[i]] for i in range(CELLS)], int(first), int(last)


def clean(p):
    s = p.decode() if isinstance(p, bytes) else p
    return s.rstrip('0').rstrip('.') if '.' in s else s


def fetch(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'tajump-data'}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None      # not there yet
            err = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            err = e
        time.sleep(3 * (i + 1))
    raise err


def one(job):
    coin, day, big = job
    name = f'{coin}USDT/{coin}USDT-aggTrades-{day}.zip'
    want = fetch(HOST + name + '.CHECKSUM')
    raw = want and fetch(HOST + name)
    if not raw:
        return coin, day, None
    assert hashlib.sha256(raw).hexdigest() == want.decode().split()[0], (name, 'checksum does not match')
    with zipfile.ZipFile(io.BytesIO(raw)) as z, z.open(z.namelist()[0]) as f:
        return coin, day, count(io.BufferedReader(f, 1 << 20), day, big)[0]


def read(day):
    if not os.path.exists(path(day)):
        return {}
    have = {}
    with open(path(day), newline='', encoding='utf-8') as f:
        for r in list(csv.reader(f))[1:]:
            have.setdefault(r[0], []).append(r[2:])
    return have


def write(day, have, order):
    os.makedirs(os.path.dirname(path(day)), exist_ok=True)
    with open(path(day), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(HEAD)
        for coin in order:
            for i, r in enumerate(have.get(coin, [])):
                w.writerow([coin, f'{i // 4:02d}:{i % 4 * 15:02d}'] + list(r))


def main():
    c = config()
    order = list(c['coins'])
    day, end = dt.date.fromisoformat(c['start']), dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(1)
    jobs = {}
    while day <= end:
        d = str(day)
        gone = [x for x in order if x not in read(d)]
        if gone:
            jobs[d] = gone
        day += dt.timedelta(1)
    print(sum(map(len, jobs.values())), 'files to look for', flush=True)
    late, bad, t0 = [], [], time.time()
    new, left = {d: {} for d in jobs}, {d: len(jobs[d]) for d in jobs}
    with concurrent.futures.ProcessPoolExecutor(os.cpu_count()) as pool:
        work = {pool.submit(one, (x, d, c['coins'][x]['big'])): (x, d) for d in jobs for x in jobs[d]}
        for w in concurrent.futures.as_completed(work):
            coin, d = work.pop(w)
            try:
                rows = w.result()[2]
                if rows is None:
                    late.append((d, coin))
                else:
                    new[d][coin] = rows
            except Exception as e:      # one bad file must not stop the others; it is tried again next time
                bad.append((d, coin, repr(e)[:200]))
            left[d] -= 1
            if left[d] == 0 and new[d]:
                write(d, {**read(d), **new[d]}, order)
                print(d, len(new[d]), 'coins', round(time.time() - t0), 's', flush=True)
                new[d] = {}
    if late:
        print('not posted yet:', ', '.join(sorted({d for d, _ in late})), len(late), 'files', flush=True)
    for b in bad:
        print('trouble:', *b, flush=True)
    old = [d for d in {x[0] for x in late + bad} if (end - dt.date.fromisoformat(d)).days > 3]
    if old:      # more than three days behind: let the run fail so that somebody hears about it
        sys.exit('still missing after three days: ' + ', '.join(sorted(old)))


if __name__ == '__main__':
    main()
