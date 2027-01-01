"""Causal, offline BTC Spot model comparison on frozen hourly Binance archives."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal as D
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean

from scripts import strat01_binance_holdout as h
from scripts import strat01_four_hour_spot as spot
from scripts import strat01_participation as p
from scripts.strat01_binance_holdout import require

PLAN = h.PLAN.with_name("2026-12-31-btc-ten.json")
PLAN_SHA = "1d576940eb9254a909a1062ba683fa07ac13c7f87e15ab0ee140acc52b0843f9"
ENGINE_SHA = "4ba7345345a6b1c334cc0cdbb17ae277a91d25eadc50e26d1a46729708b9b715"
FIRST_SHA = "c1d6c09f1836ae46551202002da0694aaf646b77123eb0a4b14e7c64161f61c9"
NAMES = ("power", "analog", "bayes", "fourier", "gradient",
         "kalman", "ewma", "reversion", "markov", "flow")
SYMBOL = "BTCUSDT"
COMPARISONS = 874
HURDLE = .0041
GENESIS = datetime(2009, 1, 3, tzinfo=timezone.utc).timestamp()


def plan():
    obj = json.loads(spot.pinned(PLAN, PLAN_SHA))
    require(tuple(obj["models"]) == NAMES and obj["symbol"] == SYMBOL, "Invalid model plan")
    spot.pinned(Path(p.__file__), ENGINE_SHA)
    p.check_sources()
    return obj


def validate(seq, hours):
    require(len(seq) == hours and hours >= 180*24 and hours % 24 == 0, "Incomplete calendar")
    for i, bar in enumerate(seq):
        require(bar.t == h.epoch(0)+i*3600 and bar.trades > 0 and bar.volume > 0
                and bar.quote > 0 and 0 <= bar.taker_quote <= bar.quote
                and 0 < bar.low <= min(bar.open,bar.close) <= max(bar.open,bar.close) <= bar.high,
                "Bad hour or clock")


def load(root, digest, final):
    config = plan()
    first = json.loads(spot.pinned(root/"development.json", FIRST_SHA))
    pins = json.loads(spot.pinned(root/("reserved.json" if final else "development.json"), digest))
    last = 34 if final else 10
    expected = {f"{SYMBOL}-1h-{h.month(i)}.zip{ext}" for i in range(last)
                for ext in ("", ".CHECKSUM")}
    require(set(pins) == expected and all(pins.get(k) == v for k,v in first.items()),
            "Changed archive set")
    for key, item in pins.items():
        require(item["url"] == "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h/"+key,
                "Unexpected venue or archive")
    info = json.loads(spot.pinned(root/"filters.json",config["filters"]))
    selected = [s for s in info["symbols"] if s["symbol"] == SYMBOL]
    rule = h.rules_from({"symbols":selected}, (SYMBOL,))[SYMBOL]
    places = selected[0]["baseCommissionPrecision"]
    require(type(places) is int and 0 <= places <= 12, "Invalid base fee precision")
    bars = [bar for i in range(last) for bar in h.archive(root,pins,SYMBOL,i)]
    validate(bars,(h.epoch(last)-h.epoch(0))//3600)
    return bars, rule, D(1).scaleb(-places)


def line(xs, ys):
    x, y = fmean(xs), fmean(ys)
    var = math.fsum((v-x)**2 for v in xs)
    slope = math.fsum((a-x)*(b-y) for a,b in zip(xs,ys,strict=True))/var if var else 0.
    return slope, y-slope*x


def harmonic(returns):
    require(len(returns) == 84, "Fourier window")
    # Complete cycles give orthogonal sine/cosine pairs. At the next
    # observation, phase is zero for every period, so only cosine contributes.
    return fmean(returns) + sum(2*fmean(r*math.cos(math.tau*j/period)
                                        for j,r in enumerate(returns))
                                for period in (7,14,28))


def logistic(features, outcomes, current):
    weights = [0.]*4
    for _ in range(24):
        gradients = [0.]*4
        for row,y in zip(features,outcomes,strict=True):
            z = sum(a*b for a,b in zip(row,weights))
            err = y-1/(1+math.exp(-z))
            for k,x in enumerate(row):
                gradients[k] += err*x
        weights = [w+.5*g/len(features) for w,g in zip(weights,gradients)]
    return sum(a*b for a,b in zip(current,weights)) > 0


def decision(seq, i):
    """Index i is the first unseen hour. Latest training exit precedes i by 11 hours."""
    require(type(i) is int and 180*24 <= i <= len(seq) and i % 24 == 0, "Invalid boundary")
    day = seq[i-1].t+3600
    closes = [seq[j].close for j in range(i-180*24+23,i,24)]
    prices = [math.log(v/spot.SCALE) for v in closes]
    age = (day-GENESIS)/86400
    m, b = line([math.log(age-k) for k in range(179,-1,-1)],prices)
    power = b+m*math.log(age+.5)-prices[-1] > math.log1p(HURDLE)

    def imbalance(hours):
        return 2*sum(x.taker_quote for x in hours)/sum(x.quote for x in hours)-1

    triples, features, returns = [], [], []
    for lag in range(90,-1,-1):
        j, k = i-lag*24, 179-lag
        prior = tuple(prices[k-a]-prices[k-a-1] for a in range(3))
        triples.append(prior)
        features.append((1.,math.tanh(prior[0]/.02),math.tanh((prices[k]-prices[k-7])/.05),
                         math.tanh(imbalance(seq[j-24:j])/.1)))
        if lag:
            returns.append(seq[j+13].open/seq[j+1].open-1)

    nearest = sorted(range(90),key=lambda j:math.dist(triples[-1],triples[j]))[:7]
    analog = fmean(returns[j] for j in nearest) > HURDLE
    labels = [r > HURDLE for r in returns]
    peers = [y for y,x in zip(labels,triples[:-1]) if (x[0]>0) == (triples[-1][0]>0)]
    bayes = (1+sum(peers))/(2+len(peers)) > .5
    fourier = harmonic(returns[-84:]) > HURDLE
    gradient = logistic(features[:-1],labels,features[-1])
    mean, variance, ewma, mass = 0., 1., 0., 0.
    for r in returns:
        variance += .05
        gain = variance/(variance+1)
        mean += gain*(r-mean)
        variance *= 1-gain
        ewma, mass = .9*ewma+r, .9*mass+1
    m, b = line(prices[-60:-1],prices[-59:])
    reversion = 0 < m < 1 and b+(m-1)*prices[-1] > math.log1p(HURDLE)
    states = [1 if r > HURDLE else -1 if r < -HURDLE else 0 for r in returns]
    counts = Counter(y for x,y in zip(states,states[1:]) if x == states[-1])
    markov = counts.total() >= 5 and counts[1] > max(counts[0],counts[-1])
    flow = (imbalance(seq[i-24:i-12]) > 0 and imbalance(seq[i-12:i]) > 0
            and closes[-1] > closes[-2])
    trend = 100*closes[-1]
    regime = "up" if trend > 105*closes[-31] else "down" if trend < 95*closes[-31] else "sideways"
    return [power,analog,bayes,fourier,gradient,mean>HURDLE,ewma/mass>HURDLE,reversion,markov,flow],regime


def variants(votes):
    require(len(votes) == 10 and all(type(x) is bool for x in votes), "Invalid votes")
    n = sum(votes)
    return {"all":n >= 7, **dict(zip(NAMES,votes)),
            **{"drop_"+name:n-x >= 7 for name,x in zip(NAMES,votes)}}


def regimes(daily, labels):
    require(len(daily)==len(labels) and set(labels) <= {"up","down","sideways"}, "Bad regime grid")
    result = {}
    for k in ("up","down","sideways"):
        factors = [b/a for a,b,l in zip([100.]+daily,daily,labels) if l == k]
        result[k] = {"days":len(factors),"return":math.prod(factors)-1 if factors else None}
    return result

def run_path(inputs, decisions, name, cuts):
    seq,rule,quantum = inputs
    start = (h.epoch(cuts[0])-h.epoch(0))//3600
    selected = [(i,x) for i,x in decisions.items() if i >= start]
    schedule = {i:SYMBOL for i,(votes,_) in selected if variants(votes)[name]}
    cases = [(c,f,1,False) for c in ("quote","base") for f in (1,2)]
    if name == "all":
        cases += [("quote",1,2,False),("quote",1,1,True),("quote",1,2,True)]
    paths = []
    for currency,factor,delay,thin in cases:
        a = p.simulate({SYMBOL:seq},{SYMBOL:rule},{SYMBOL:quantum},start,len(seq),
                       schedule,factor,currency,symbols=(SYMBOL,),comparisons=COMPARISONS,
                       delay=delay,thin=thin)
        a["delay_hours"], a["thin"] = delay, thin
        a["regimes"] = regimes(a["daily_equity"], [x[1] for _,x in selected])
        a["panels"] = p.prior.panels(a,cuts)
        paths.append(a)
    return paths


def init_worker(inputs, decisions):
    global _shared
    _shared = inputs, decisions


def worker(task):
    key, cuts = task
    return key, run_path(*_shared, key.split("/")[0], cuts)


def study(root, digest, final, workers=1):
    config = plan()
    inputs = load(root,digest,final)
    seq = inputs[0]
    begin = (h.epoch(6)-h.epoch(0))//3600
    decisions = {i:decision(seq,i) for i in range(begin,len(seq),24)}
    periods = ({"reserved":[10,16,22,28,34],"continuous":[6,10,16,22,28,34]}
               if final else {"development":[6,10]})
    models = tuple(variants([False]*10))
    tasks = [(name+"/"+span,cuts) for name in models for span,cuts in periods.items()]
    if workers == 1:
        paths = {key:run_path(inputs,decisions,key.split("/")[0],cuts) for key,cuts in tasks}
    else:
        require(type(workers) is int and 2 <= workers <= 8, "Invalid worker count")
        with ProcessPoolExecutor(workers,initializer=init_worker,initargs=(inputs,decisions)) as pool:
            paths = dict(pool.map(worker,tasks))
    return {"id":config["id"],"plan_sha256":PLAN_SHA,"inputs_sha256":digest,"engine_sha256":ENGINE_SHA,
            "implementation_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "symbol":SYMBOL,"hours":len(seq),"comparisons":COMPARISONS,"models":NAMES,
            "decisions":[{"utc":spot.iso(seq[i].t),"votes":votes,"regime":r}
                         for i,(votes,r) in decisions.items()],
            "paths":paths,"historical_screen":{name:bool(final and all(
                x["passed"] for span in periods for x in paths[name+"/"+span])) for name in models},
            "scope":"EXPLORATORY_HISTORICAL_SPOT_ONLY","financial_decision":"NO-GO",
            "live_trading":"DISABLED","authorized_capital":0,"actual_pnl":None,
            "actual_cost_verified":False,"qualified_days":0}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private-inputs",required=True,type=Path)
    cli.add_argument("--index-sha256",required=True)
    cli.add_argument("--out",required=True,type=Path)
    cli.add_argument("--final",action="store_true")
    cli.add_argument("--workers",type=int,default=1,choices=range(1,9))
    args = cli.parse_args()
    if args.out.resolve().is_relative_to(spot.ROOT):
        cli.error("Write a new private file outside the repository")
    spot.write(args.out,study(args.private_inputs,args.index_sha256,args.final,args.workers))
