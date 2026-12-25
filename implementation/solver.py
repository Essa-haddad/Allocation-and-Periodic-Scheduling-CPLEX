"""Phase 4 additions to the released Bounded Benders master and Phase 3 timing adapter."""
import gc
import math
import os
import sys
import xml.etree.ElementTree as ET
from decimal import Decimal
from fractions import Fraction
from functools import partial
from itertools import chain, combinations
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "vendor" / "APSP-toolset"
GRAPHS = VENDOR / "benchmark" / "graphs"
sys.path.insert(0, str(VENDOR))

# (resource workload, dependency cycle)
VARIANTS = {"A_workload": (True, False), "B_cycle": (False, True), "C_combined": (True, True)}
TOL = 1e-6
SETTINGS = dict(release="1.0.2", threads=1, slots=4, master_gap=0, mip_gap=1e-6,
                absolute_mip_gap=0, benders_epsilon=1e-9, master_screen=TOL, validation=TOL,
                recovery_seconds=10, max_iterations=1_000_000, python_hash_seed=0,
                cplex_seed="default", official_seconds=3600, pilot_seconds=30)


def read_xml(graph):
    root = ET.parse(graph)
    times = {}
    for task in root.iter("actorProperties"):
        times[task.get("actor")] = {
            p.get("type"): int(p.find("executionTime").get("time")) for p in task.findall("processor")
        }
    channels = [(c.get("srcActor"), int(c.get("initialTokens", 0)), c.get("dstActor"))
                for c in root.iter("channel")]
    return times, channels


def cycle_bound(times, channels):
    shortest = {t: min(times[t].values()) for t in times}
    edges = {t: {} for t in times}
    for a, depth, b in channels:
        # Smaller depth is stronger for every nonnegative period.
        edges[a][b] = min(depth, edges[a].get(b, depth))

    best = Fraction(0)
    def visit(a, duration, depth):
        nonlocal best
        duration += shortest[a]
        for b, d in edges[a].items():
            if b == start:
                if depth + d == 0:
                    if duration > 0:
                        raise ValueError("Infeasible positive-duration cycle with zero depth")
                else:
                    best = max(best, Fraction(duration, depth + d))
            elif b > start and b not in path:
                path.add(b)
                visit(b, duration, depth + d)
                path.remove(b)

    # Each simple cycle starts at its least task, including one-task cycles.
    for start in times:
        path = {start}
        visit(start, 0, 0)
    return best


def add_bounds(master, graph, variant):
    workload, cycle = VARIANTS[variant]
    mdl = master.model
    mu, x = master.decision_vars.mu, master.decision_vars.x
    times = master.data.TASKS
    resources = sorted(set().union(*times.values()))
    if workload:
        for r in resources:
            load = mdl.sum(times[t][r] * x[t, r] for t in times if r in times[t])
            mdl.add_constraint(mu >= load, ctname="workload_" + r)
    bound = None
    if cycle:
        bound = cycle_bound(*read_xml(graph))
        # Integer coefficients express the exact rational bound without rounding.
        mdl.add_constraint(bound.denominator * mu >= bound.numerator, ctname="cycle")
    return dict(workload_rows=len(resources) if workload else 0,
                cycle_bound=float(bound) if cycle else None,
                cycle_fraction=str(bound) if cycle else None)


def check_schedule(graph, period, starts, allocation, bounded=True):
    times, channels = read_xml(graph)
    mu = Decimal(str(period))
    if not mu.is_finite() or mu <= 0 or set(times) != set(starts) or set(times) != set(allocation):
        return "invalid period or task set", None
    if any(allocation[t] not in times[t] or not math.isfinite(starts[t]) for t in times):
        return "invalid allocation or start", None
    s = {t: Decimal(str(starts[t])) for t in times}
    length = {t: times[t][allocation[t]] for t in times}
    residual = {"start": -min(s.values()), "self": max(length.values()) - mu}
    if bounded:
        B = len(times) + len(set().union(*times.values()))
        residual["start bound"] = max(s.values()) - B * mu
    for a, d, b in channels:
        residual["dependency"] = max(residual.get("dependency", 0), s[a] + length[a] - s[b] - d * mu)
    for a, b in combinations(times, 2):
        if allocation[a] == allocation[b]:
            gap = ((s[b] - s[a]) % mu + mu) % mu
            residual["overlap"] = max(residual.get("overlap", 0), length[a] - gap, length[b] - (mu - gap))
    worst = max(residual, key=residual.get)
    return worst, float(max(0, residual[worst]))


def build(graph):
    from models.utilities import APSPModelData
    from models.bounded.bounded_Benders import BoundedMagnantiWongBenders
    data = APSPModelData(str(graph.parent) + os.sep, graph.name)
    model = BoundedMagnantiWongBenders("Bounded Benders", data)
    model.set_iterations(SETTINGS["max_iterations"])
    model.write_error_log = propagate_error
    return model


def propagate_error(*args):
    raise


def solve_part(part, clock, master, time_limit):
    mdl = part.model
    params = mdl.parameters
    params.threads = SETTINGS["threads"]
    params.mip.tolerances.mipgap = SETTINGS["master_gap" if master else "mip_gap"]
    params.mip.tolerances.absmipgap = SETTINGS["absolute_mip_gap"]
    params.timelimit = time_limit
    part.res = mdl.solve(log_output=False)
    details = mdl.solve_details
    clock.append(details.time)
    if part.res is None or details.status_code not in (1, 101, 102):
        raise ValueError(f"{mdl.name}: CPLEX {details.status_code}, {details.status}")
    if master:
        for v in chain(mdl.iter_integer_vars(), mdl.iter_binary_vars()):
            if abs(v.solution_value - round(v.solution_value)) > SETTINGS["master_screen"]:
                raise ValueError(f"Nonintegral master decision {v.name} = {v.solution_value:.12g}")


def iteration_solve(part, clock, master, deadline, previous_lps, print_output, time_limit):
    if master:
        # The driver has used the previous LP solutions to add its cut.
        for lp in previous_lps:
            lp.end()
        previous_lps.clear()
    else:
        previous_lps.append(part.model)
    remaining = deadline - perf_counter()
    if remaining <= 0:
        raise ValueError("Benders time limit exceeded")
    solve_part(part, clock, master, min(time_limit, remaining))


def recover(model, graph, row):
    start = perf_counter()
    clock = []
    try:
        assignment = model.best_master_problem_extract
        primal = model.primal_sub_problem
        primal.setup_constraints(assignment)
        solve_part(primal, clock, False, SETTINGS["recovery_seconds"])
        allocation = {}
        for (t, r), x in assignment.x.items():
            if min(abs(x), abs(1 - x)) > TOL or (x > 0.5 and t in allocation):
                raise ValueError(f"Invalid allocation for {t}")
            if x > 0.5:
                allocation[t] = r
        mu = primal.get_objective()
        starts = {t: v.solution_value for t, v in primal.decision_vars.s.items()}
        worst, violation = check_schedule(graph, mu, starts, allocation)
        row.update(period=mu, starts=starts, allocation=allocation, worst_constraint=worst,
                   max_violation=violation, feasible=violation is not None and violation <= TOL)
    except Exception as exc:
        row["recovery_error"] = str(exc)
    finally:
        row.update(recovery_seconds=perf_counter() - start, recovery_cplex_seconds=sum(clock))


def classify(row):
    native = row["raw_status"]
    if "error  1016" in native.lower() or "1016:" in native or "promotional version" in native.lower():
        return "license restriction"
    if native.startswith("Nonintegral master decision"):
        return "master integrality screen"
    if "time limit" in native.lower() or (native == "optimal solution" and row["solve_seconds"] > row["budget"]):
        return "time limit"
    if native != "optimal solution" or row["feasible"] is None:
        return "solver error"
    if not row["feasible"]:
        return "schedule check failed"
    lo, hi, mu = row["lower"], row["upper"], row["period"]
    if (lo is None or hi is None or abs(hi - lo) > SETTINGS["benders_epsilon"]
            or max(abs(mu - lo), abs(mu - hi)) > TOL * max(1, mu)):
        return "unverified bound"
    return "verified optimal"


def run(graph, variant, budget):
    start = perf_counter()
    parts, previous_lps, clock = [], [], []
    row = dict(instance=graph.stem, variant=variant, budget=budget, raw_status="",
               period=None, starts=None, allocation=None, feasible=None, max_violation=None,
               lower=None, upper=None, absolute_gap=None, relative_gap=None, iterations=0,
               preprocessing_seconds=0, solve_seconds=0, recovery_seconds=0,
               workload_rows=0, cycle_bound=None, cycle_fraction=None)
    try:
        model = build(graph)
        primary = model.master_problem
        parts = [primary, model.dual_sub_problem, model.auxiliary_sub_problem, model.primal_sub_problem]
        if model.epsilon != SETTINGS["benders_epsilon"]:
            raise ValueError("Unexpected Benders tolerance")
        row.update(original_rows=primary.model.number_of_constraints,
                   variables=primary.model.number_of_variables, seed=primary.model.parameters.randomseed.get())
        begin = perf_counter()
        row["setup_seconds"] = begin - start
        row.update(add_bounds(primary, graph, variant))
        row.update(rows=primary.model.number_of_constraints, preprocessing_seconds=perf_counter() - begin)
        for part in parts[:3]:
            part.solve = partial(iteration_solve, part, clock, part is primary, begin + budget, previous_lps)
        try:
            model.solve(False, log_verbosity=0, time_out=budget - (perf_counter() - begin))
            row["raw_status"] = model.get_status()
        except Exception as exc:
            row.update(raw_status=str(exc), error_type=type(exc).__name__)
        elapsed = perf_counter() - begin
        row.update(solve_seconds=elapsed, driver_seconds=elapsed - row["preprocessing_seconds"],
                   iterations=0 if model.iteration is None else model.iteration + 1,
                   final_rows=primary.model.number_of_constraints)
        lo, hi = model.lower_bound, model.upper_bound
        if math.isfinite(lo):
            row["lower"] = lo
        if math.isfinite(hi):
            row["upper"] = hi
        if math.isfinite(lo) and math.isfinite(hi):
            row.update(absolute_gap=abs(hi-lo), relative_gap=abs(hi-lo)/max(1, abs(hi)))
        if model.best_master_problem_extract is not None:
            recover(model, graph, row)
    except Exception as exc:
        row.update(raw_status=str(exc), error_type=type(exc).__name__)
    finally:
        for part in parts:
            part.model.end()
            vars(part).pop("solve", None)
        for lp in previous_lps:
            if lp.get_engine() is not None:
                lp.end()
        gc.collect()
    row.update(status=classify(row), cplex_seconds=sum(clock), wall_seconds=perf_counter()-start)
    return row
