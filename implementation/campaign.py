"""Run from the Phase 4 directory with the licensed Python interpreter."""
import csv
import ctypes
import hashlib
import json
import msvcrt
import os
import platform
import sqlite3
import subprocess
import sys
import time
import zipfile
from collections import Counter
from contextlib import closing
from pathlib import Path

import psutil
from solver import ROOT, GRAPHS, SETTINGS, VARIANTS, TOL, run, classify, check_schedule

os.environ["PYTHONHASHSEED"] = "0"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ["MPLCONFIGDIR"] = str(ROOT / "results" / "mpl")
os.environ["MPLBACKEND"] = "Agg"
SLOTS = SETTINGS["slots"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(name):
    with (ROOT / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def verify_inputs():
    for line in (ROOT/"SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if sha(ROOT/name) != digest:
            raise ValueError("Input changed: " + name)
    plan = read_csv("two_worker_plan.csv")
    graphs = {r["instance"]:r for r in plan}
    groups = Counter((p["worker"], p["group"]) for p in plan)
    if (len(plan) != 120 or len(groups) != 12 or set(groups.values()) != {10}
            or set(graphs) != {p.stem for p in GRAPHS.glob("*.xml")} or len(graphs)!=120):
        raise ValueError("Invalid Phase 3 assignment plan")
    jobs = read_csv("experiments.csv")
    if len(jobs)!=360 or {(j["instance"],j["variant"]) for j in jobs} != {
            (g,v) for g in graphs for v in VARIANTS}:
        raise ValueError("Duplicate or missing experiment")
    for j in jobs:
        g = j["instance"]
        if (any(j[k]!=graphs[g][k] for k in ("worker","group"))
                or j["xml_sha256"] != sha(GRAPHS/(g+".xml"))
                or (j["threads"],j["slots"],j["seconds"])!=("1","4","3600")):
            raise ValueError("Graph, ownership or settings mismatch: "+g)
    if json.loads((ROOT/"protocol.json").read_text()) != SETTINGS:
        raise ValueError("Protocol mismatch")


def environment():
    import cplex
    import docplex
    from models.bounded.bounded_Benders import BoundedMagnantiWongBenders
    with cplex.Cplex() as cpx:
        version = cpx.get_version()
    if (version, docplex.__version__) != ("22.2.0.0","2.32.264") or sys.version_info[:2] != (3,11):
        raise ValueError("Use Python 3.11, licensed CPLEX 22.2.0.0 and DOcplex 2.32.264")
    return dict(cpu=platform.processor(), physical_cores=psutil.cpu_count(False),
                logical_cpus=psutil.cpu_count(), ram_gib=round(psutil.virtual_memory().total/2**30,2),
                system=platform.platform(), python=platform.python_version(),
                cplex=version, docplex=docplex.__version__)


def assignments(worker, pilot=False):
    jobs = {}
    for j in read_csv("experiments.csv"):
        if int(j["worker"])==worker and (not pilot or j["pilot"]=="1"):
            jobs[j["instance"]+"-"+j["variant"]] = j
    if len(jobs) != (18 if pilot else 180):
        raise ValueError("Wrong assignment count")
    return jobs


def identity(worker, pilot):
    return dict(worker=worker, stage="pilot" if pilot else "official",
                budget=SETTINGS["pilot_seconds" if pilot else "official_seconds"], settings=SETTINGS,
                implementation_sha256=sha(ROOT/"SHA256SUMS"), protocol_sha256=sha(ROOT/"protocol.json"))


def validate(rows, worker, pilot=False, complete=False):
    jobs = assignments(worker, pilot)
    expected = identity(worker, pilot)
    seen = {}
    for r in rows:
        key = r["instance"]+"-"+r["variant"]
        if key in seen or key not in jobs:
            raise ValueError("Duplicate or unassigned result: "+key)
        job = jobs[key]
        if (any(r[k]!=v for k,v in expected.items()) or r["xml_sha256"]!=job["xml_sha256"]
                or r["machine"]["cplex"]!="22.2.0.0" or r["machine"]["docplex"]!="2.32.264"
                or r["slot"] not in range(1,SLOTS+1) or r["status"]!=classify(r)
                or r["status"]=="license restriction" or r["wall_seconds"]<0):
            raise ValueError("Incompatible result: "+key)
        if r["period"] is not None:
            _, violation = check_schedule(GRAPHS/(r["instance"]+".xml"),r["period"],r["starts"],r["allocation"])
            if violation != r["max_violation"] or r["feasible"]!=(violation is not None and violation<=TOL):
                raise ValueError("Witness mismatch: "+key)
        seen[key] = r
    if complete and seen.keys()!=jobs.keys():
        raise ValueError(f"Missing {len(jobs)-len(seen)} records")
    return seen


def folder(worker, pilot):
    return ROOT/"results"/("pilot" if pilot else "official")/f"worker-{worker}"


def records(base):
    return [json.loads(p.read_bytes()) for p in sorted(base.glob("slot-*/*.json"))]


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w",encoding="utf8") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def export(worker):
    base = folder(worker,False)
    validate(records(base),worker,complete=True)
    out = ROOT/f"Phase_4_Worker_{worker}_Results.zip"
    with zipfile.ZipFile(out.with_suffix(".tmp"),"w",zipfile.ZIP_DEFLATED) as z:
        for path in sorted(base.glob("slot-*/*.json")):
            z.write(path,path.relative_to(base))
    os.replace(out.with_suffix(".tmp"),out)
    print(out, sha(out), flush=True)


def live(pid, birth):
    try:
        return psutil.Process(pid).create_time()==birth
    except psutil.NoSuchProcess:
        return False


def slot(worker, pilot, number, epoch):
    machine = environment()
    base = folder(worker,pilot)
    out = base/f"slot-{number}"
    out.mkdir(exist_ok=True)
    jobs = assignments(worker,pilot)
    meta = identity(worker,pilot)
    proc = psutil.Process()
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    with closing(sqlite3.connect(base/"queue.sqlite",timeout=30)) as db:
        while True:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if (base/"pause").exists():
                    return
                job = db.execute("SELECT id FROM jobs WHERE epoch=? AND state='pending' ORDER BY rowid LIMIT 1",
                                 (epoch,)).fetchone()
                if not job:
                    return
                key = job[0]
                started = time.time()
                db.execute("UPDATE jobs SET state='running',slot=?,pid=?,birth=?,started=? WHERE id=?",
                           (number,proc.pid,proc.create_time(),started,key))
            j = jobs[key]
            graph = GRAPHS/(j["instance"]+".xml")
            if sha(graph)!=j["xml_sha256"]:
                raise ValueError("Changed XML: "+key)
            row = run(graph,j["variant"],meta["budget"])
            row.update(meta,slot=number,group=j["group"],xml_sha256=j["xml_sha256"],
                       started_utc=started,finished_utc=time.time(),machine=machine,
                       rss_mib=round(proc.memory_info().rss/2**20,1))
            if (row["status"]=="license restriction" or "rows" not in row
                    or (row["status"]=="solver error" and row["iterations"]<=1 and not row["cplex_seconds"])):
                (base/"pause").touch()
                save(base/f"blocked-{number}.json",row)
                raise RuntimeError(row["raw_status"])
            save(out/(key+".json"),row)
            with db:
                db.execute("UPDATE jobs SET state='done' WHERE id=?",(key,))
            print(number,key,row["status"],round(row["wall_seconds"],2),flush=True)


def supervise(worker,pilot):
    base = folder(worker,pilot)
    with (base/"supervisor.lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        verify_inputs()
        print(environment(),flush=True)
        epoch = time.time_ns()
        with closing(sqlite3.connect(base/"queue.sqlite", timeout=30)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,state TEXT,epoch INTEGER,"
                       "slot INTEGER,pid INTEGER,birth REAL,started REAL)")
            for pid,birth in db.execute("SELECT pid,birth FROM jobs WHERE state='running'"):
                if live(pid,birth):
                    raise RuntimeError("A slot is still active. Wait before resuming.")
            # A crash after atomic publication but before the SQL update is safe.
            done = validate(records(base),worker,pilot)
            db.execute("DELETE FROM jobs")
            for key in assignments(worker,pilot):
                db.execute("INSERT INTO jobs(id,state,epoch) VALUES(?,?,?)",
                           (key,"done" if key in done else "pending",epoch))
            (base/"pause").unlink(missing_ok=True)
        children = []
        for i in range(1,SLOTS+1):
            with (base/f"slot-{i}.log").open("ab") as log:
                args = [sys.executable,"-B","-u","campaign.py","slot",str(worker),str(i),str(epoch)]
                children.append(subprocess.Popen(args+(["--pilot"] if pilot else []),
                                                 stdout=log,stderr=subprocess.STDOUT))
        codes = [p.wait() for p in children]
        if any(codes):
            raise RuntimeError(f"Slot exit codes {codes}. Inspect logs and resume.")
        if not (base/"pause").exists():
            validate(records(base),worker,pilot,complete=True)
            if not pilot:
                export(worker)
            print("Complete",flush=True)


def status(worker,pilot):
    base = folder(worker,pilot)
    jobs = assignments(worker,pilot)
    rows = records(base)
    counts = Counter(r["status"] for r in rows)
    done = {r["instance"]+"-"+r["variant"] for r in rows}
    now = time.time()
    running = {}
    if (base/"queue.sqlite").exists():
        with closing(sqlite3.connect(base/"queue.sqlite")) as db:
            for k,i,pid,birth,start in db.execute("SELECT id,slot,pid,birth,started FROM jobs WHERE state='running'"):
                if k not in done and live(pid,birth):
                    running[k] = now-start
                    print(f"Slot {i}  PID {pid}  {k}  {now-start:.0f}s")
    n = len(rows)
    first = min([r["started_utc"] for r in rows]+[now-s for s in running.values()]+[now])
    last = now if running else max([r["finished_utc"] for r in rows],default=now)
    cap = identity(worker,pilot)["budget"]
    estimate = sum(max(0,min(cap,float(j["historical_seconds"]))-running.get(k,0))
                   for k,j in jobs.items() if k not in done)/SLOTS
    print(f"{n}/{len(jobs)} ({100*n/len(jobs):.1f}%)  active {len(running)}  pending {len(jobs)-n-len(running)}")
    print("Verified",counts["verified optimal"],"timeouts",counts["time limit"],
          "other",n-counts["verified optimal"]-counts["time limit"],dict(counts))
    print(f"Elapsed {(last-first)/3600:.2f}h including pauses. Historical estimate left at 4 slots {estimate/3600:.2f}h.")
    print(f"CPU {psutil.cpu_percent(0.4)}%  RAM {psutil.virtual_memory().percent}%")


if __name__=="__main__":
    os.chdir(ROOT)
    action, worker = sys.argv[1], int(sys.argv[2])
    pilot = "--pilot" in sys.argv
    if worker not in (1,2) or (pilot and worker!=1):
        raise ValueError("Invalid worker or stage")
    base = folder(worker,pilot)
    if action=="slot":
        slot(worker,pilot,int(sys.argv[3]),int(sys.argv[4]))
    elif action=="supervise":
        supervise(worker,pilot)
    elif action=="status":
        status(worker,pilot)
    elif action=="pause":
        (base/"pause").touch()
    else:
        verify_inputs()
        if action=="verify":
            print(environment(),len(assignments(worker,pilot)),"jobs",identity(worker,pilot)["implementation_sha256"])
        elif action=="export":
            export(worker)
        elif action in ("start","resume"):
            base.mkdir(parents=True,exist_ok=True)
            with (base/"controller.log").open("ab") as log:
                p = subprocess.Popen([sys.executable,"-B","-u","campaign.py","supervise",*sys.argv[2:]],
                                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                                     stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
            print("Supervisor PID",p.pid,"- check status and",base/"controller.log")
        else:
            raise ValueError("Use verify, start, status, pause, resume or export")
