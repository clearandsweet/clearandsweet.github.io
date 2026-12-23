"""Rebuild the whole study from the project's processed tables (about two minutes).  usage: python run_study.py"""
import subprocess, sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); ENV = {**os.environ, "OPENBLAS_NUM_THREADS": "3", "OMP_NUM_THREADS": "3", "PYTHONUTF8": "1"}
def run(*names):
    t = time.time(); p = [(n, subprocess.Popen([sys.executable, os.path.join(HERE, n)], env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")) for n in names]; bad = False
    for n, q in p: o = q.communicate()[0]; bad |= q.returncode != 0; print(f"== {n} ({'ok' if q.returncode == 0 else 'FAILED'})"); print(o if q.returncode else "\n".join(o.splitlines()[-2:]))
    print(f"   {time.time() - t:.0f} s"); 
    if bad: sys.exit(1)
if __name__ == "__main__":
    run("tables.py"); run("lists_study.py", "grader.py", "copying.py", "method_check.py"); run("spread.py", "techs.py", "players.py"); run("clinic.py"); run("build_page.py")
