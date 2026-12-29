"""Turn the daily CSV files into one small JSON per coin, ready to be read by a web page.

    python3 build.py site      write site/who-BTC.json and the others, and copy bots.json and paper.json
    python3 build.py --age 4   fail if any coin still lacks a day that is more than four days old
    python3 build.py --same site https://…/
                               print old=yes if that address serves something else than the files in site

Each JSON holds the same numbers in three cell sizes (in minutes):
1440 = every day, 60 = the last 200 days, 15 = the last 30 days.
"""
import csv, datetime as dt, glob, html, http.client, json, os, shutil, sys, urllib.error, urllib.request

from count import CELLS, HERE, config

KEEP = {1440: None, 60: 200, 15: 30}


def load():
    """{coin: {day: 96 rows}}"""
    data = {}
    for f in sorted(glob.glob(os.path.join(HERE, 'cells', '*', '*.csv'))):
        day = os.path.basename(f)[:-4]
        with open(f, newline='', encoding='utf-8') as h:
            for r in list(csv.reader(h))[1:]:
                data.setdefault(r[0], {}).setdefault(day, []).append(r[2:])
    return data


def series(days):
    """One row per 15 minutes from the first day to the last: big buy, big sell, middle, small buy, small sell, price, trades."""
    d, end = dt.date.fromisoformat(min(days)), dt.date.fromisoformat(max(days))
    out, price = [], None
    while d <= end:
        rows = days.get(str(d))
        if rows is not None:
            assert len(rows) == CELLS, d
        for i in range(CELLS):
            r = rows[i] if rows else None
            if r:
                v = [int(x) for x in r[:6]]
                price = float(r[6]) if r[6] else price
                out.append([v[0], v[1], v[2] + v[3], v[4], v[5], price, int(r[7])])
            else:
                out.append([0, 0, 0, 0, 0, price, 0])      # a missing day stays empty
        d += dt.timedelta(1)
    first = next(r[5] for r in out if r[5] is not None)
    for r in out:
        if r[5] is not None:
            break
        r[5] = first
    return out


def level(rows, t0, step, unit, tick):
    k, keep = step // 15, KEEP[step]
    if keep and len(rows) > keep * CELLS:
        t0 += (len(rows) - keep * CELLS) * 900
        rows = rows[-keep * CELLS:]
    sums = [[sum(r[i] for r in rows[j:j + k]) for i in range(5)] for j in range(0, len(rows), k)]
    close = [round(rows[j + k - 1][5] / tick) for j in range(0, len(rows), k)]
    col = lambda i: [round(s[i] / unit) for s in sums]
    return dict(t0=t0, n=len(sums), a=col(0), b=col(1), m=col(2), c=col(3), d=col(4), p=[b - a for a, b in zip([0] + close, close)])


def stamp(day):
    return int(dt.datetime.fromisoformat(day + 'T00:00:00+00:00').timestamp())


def main(out):
    c, data, table = config()['coins'], load(), []
    os.makedirs(out, exist_ok=True)
    for coin, x in c.items():
        days = data.get(coin)
        if not days:
            continue
        rows, t0, unit = series(days), stamp(min(days)), x['big'] // 100
        t1 = stamp(max(days)) + 86400
        j = dict(v=2, sym=coin + 'USDT', kind='futures', big=x['big'], unit=unit, tick=x['tick'], t1=t1,
                 rate=round(sum(r[6] for r in rows[-7 * CELLS:]) / min(7, len(rows) // CELLS) / 24),
                 L={str(s): level(rows, t0, s, unit, x['tick']) for s in KEEP})
        with open(os.path.join(out, f'who-{coin}.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(j, f, separators=(',', ':'))
        table.append((coin, x['big'], min(days), max(days), len(days)))
    for name in ('bots.json', 'paper.json'):      # the bots' paper trades, copied as they are
        shutil.copy(os.path.join(HERE, name), out)
    with open(os.path.join(HERE, 'page.html'), encoding='utf-8') as f:
        page = f.read()
    tr = ''.join(f'<tr><th><a href="who-{a}.json">{a}</a></th><td>${b:,}</td><td>${b // 10:,}</td><td>{e}</td><td>{n}</td></tr>\n' for a, b, s, e, n in map(lambda r: [html.escape(str(v)) if isinstance(v, str) else v for v in r], table))
    with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(page.replace('<!-- rows -->', tr))
    print(len(table), 'coins, newest day', max(r[3] for r in table))


def age(limit):
    c, data, gone = config(), load(), []
    day, end = dt.date.fromisoformat(c['start']), dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(limit)
    while day < end:
        gone += [f'{day} {coin}' for coin in c['coins'] if str(day) not in data.get(coin, {})]
        day += dt.timedelta(1)
    print('newest day', max((max(x) for x in data.values()), default='none'))
    if gone:
        sys.exit(f'{len(gone)} files are still missing after {limit} days: ' + ', '.join(gone[-20:]))


def same(out, url):
    for name in sorted(os.listdir(out)):
        with open(os.path.join(out, name), 'rb') as f:
            mine = f.read()
        try:
            with urllib.request.urlopen(url + name, timeout=30) as r:
                old = r.read() != mine
        except urllib.error.HTTPError as e:
            old = e.code == 404
        except (OSError, http.client.HTTPException):
            old = False      # no answer says nothing, the next run looks again
        if old:
            return print('old=yes')


if __name__ == '__main__':
    if sys.argv[1] == '--age':
        age(int(sys.argv[2]))
    elif sys.argv[1] == '--same':
        same(*sys.argv[2:4])
    else:
        main(sys.argv[1])
