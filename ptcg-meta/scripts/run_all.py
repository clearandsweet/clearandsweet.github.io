"""Rebuild every table and the report from the saved data. Works on Windows, macOS and Linux.
Usage: python scripts/run_all.py [DATADIR] [TEMPLATE] [OUT_HTML]      (defaults: data, scripts/report_template.html, index.html)
Needs numpy, pandas, scipy and statsmodels in the Python that runs it.

It unpacks the gzipped tables, merges in any raw downloads (data/labs, data/jp), checks the result, runs every analysis
(steps that don't depend on each other run at the same time), writes the report and packs the tables again.
Each step writes its printout to DATADIR/out/<step>.log.
"""
import glob, gzip, os, shutil, subprocess, sys, time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
S = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(S)
arg = lambda i, d: os.path.abspath(sys.argv[i]) if len(sys.argv) > i else os.path.join(ROOT, d)
D, TPL, OUT = arg(1, "data"), arg(2, os.path.join("scripts", "report_template.html")), arg(3, "index.html")
P, O = os.path.join(D, "processed"), os.path.join(D, "out")
CACHE = os.path.join(D, "cards", "limitless_cache.json")
AT_ONCE = 5

def unpack(gz):
    p = gz[:-3]
    if os.path.exists(p) and os.path.getmtime(p) >= os.path.getmtime(gz): return
    with gzip.open(gz, "rb") as a, open(p + ".tmp", "wb") as b: shutil.copyfileobj(a, b)
    os.replace(p + ".tmp", p)
def pack(p):
    with open(p, "rb") as a, open(p + ".gz.tmp", "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as b: shutil.copyfileobj(a, b)
    os.replace(p + ".gz.tmp", p + ".gz")

# step: (steps it needs, script, arguments)
STEPS = {
    "dataset":       ([], "build_dataset.py", [D, P]),                                   # the saved tables + any new raw downloads
    "validate":      (["dataset"], "validate.py", [D]),
    "meta":          (["validate"], "meta_analysis.py", [D]),
    "features":      (["meta"], "features.py", [D, "300"]),                              # per-list resource vectors (all events)
    "event_compare": (["meta"], "event_compare.py", [D, "all", "dragapult-ex"]),         # each current event vs the rest of its format
    "rotation_CUR":  (["meta"], "rotation_analysis.py", [D, "CUR"]),
    "jp":            (["meta"], "jp_analysis.py", [D, "CUR"]),
    "damage_CUR":    (["meta"], "damage_model.py", [D, "CUR"]),
    "cardcount":     (["features"], "cardcount.py", [D, "40"]),                          # copy-count effects within archetypes
    "dimret":        (["features"], "dimret.py", [D, "40", "500"]),                      # simulated uses at 1-4 copies
    "regress":       (["dimret"], "regress.py", [D]),                                    # fitted CE weights
    "ce_cv":         (["regress"], "ce_cv.py", [D]),                                     # out-of-sample test of hand-set vs fitted weights
    "models_CUR":    (["regress"], "models.py", [D, "CUR", "250", "all"]),
    "models_CUR_day2": (["regress"], "models.py", [D, "CUR", "250", "day2"]),
    "power":         (["models_CUR"], "power.py", [D]),                                  # Card / Deck Power for every list
    "power_eval":    (["power"], "power_eval.py", [D, "CUR"]),
    "rankings":      (["models_CUR", "damage_CUR"], "rankings.py", [D, "CUR"]),
}
def run(name):
    _, script, args = STEPS[name]; log = os.path.join(O, name + ".log"); t = time.time()
    with open(log, "w", encoding="utf-8") as f:
        code = subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(S, script), *args], stdout=f, stderr=subprocess.STDOUT).returncode
    return name, code, time.time() - t, log

def main():
    t0 = time.time(); os.makedirs(O, exist_ok=True)
    for gz in glob.glob(os.path.join(P, "*.csv.gz")) + glob.glob(CACHE + ".gz"): unpack(gz)
    missing = [s for s in ("sets_en.json", "en_codes.json") if not os.path.exists(os.path.join(D, "cards", s))]
    if missing: sys.exit("missing in data/cards: " + ", ".join(missing))
    if not glob.glob(os.path.join(D, "cards", "sv*.json")): sys.exit(f"no card text yet: run  python -X utf8 scripts/fetch_card_text.py {D}  first")
    left, done, running = dict(STEPS), set(), {}
    with ThreadPoolExecutor(AT_ONCE) as ex:
        while left or running:
            for n in [n for n, (need, *_) in left.items() if set(need) <= done][:AT_ONCE - len(running)]:
                running[ex.submit(run, n)] = n; del left[n]
            for f in wait(running, return_when=FIRST_COMPLETED).done:
                n, code, sec, log = f.result(); del running[f]
                if code:
                    print(open(log, encoding="utf-8").read()[-3000:]); print(f"{n} failed (see {log})", flush=True)
                    left.clear()
                    for g in running: g.cancel()
                    os._exit(1)
                done.add(n); print(f"{n:<16} {sec:5.0f} s   (total {time.time() - t0:.0f} s)", flush=True)
    subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(S, "build_report.py"), D, TPL, OUT], check=True)
    for p in glob.glob(os.path.join(P, "*.csv")) + [CACHE]: pack(p)
    print(f"finished in {time.time() - t0:.0f} s")

if __name__ == "__main__":
    main()
