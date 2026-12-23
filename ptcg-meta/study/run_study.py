"""Rebuild the whole study from the project's processed tables (about three minutes).  usage: python run_study.py
On a busy PC: STUDY_GENTLE=1 runs one step at a time with two threads."""
import subprocess, sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); GENTLE = bool(os.environ.get("STUDY_GENTLE")); N = "2" if GENTLE else "3"; ENV = {**os.environ, "OPENBLAS_NUM_THREADS": N, "OMP_NUM_THREADS": N, "PYTHONUTF8": "1"}
def run(*names):
    if GENTLE and len(names) > 1: return [run(n) for n in names]
    t = time.time(); p = [(n, subprocess.Popen([sys.executable, os.path.join(HERE, n)], env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")) for n in names]; bad = False
    for n, q in p: o = q.communicate()[0]; bad |= q.returncode != 0; print(f"== {n} ({'ok' if q.returncode == 0 else 'FAILED'})"); print(o if q.returncode else "\n".join(o.splitlines()[-2:]))
    print(f"   {time.time() - t:.0f} s"); 
    if bad: sys.exit(1)
if __name__ == "__main__":
    run("tables.py"); run("lists_study.py", "grader.py", "copying.py", "method_check.py"); run("spread.py", "techs.py", "players.py"); run("clinic.py"); run("builder.py"); run("build_page.py")
