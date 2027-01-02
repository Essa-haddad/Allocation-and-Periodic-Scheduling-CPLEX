# APSP Phase 4 — Lower bounds for Bounded Benders

The master minimizes the repetition period. Phase 4 adds a workload inequality per processor (A), a lower bound from dependency cycles (B), or both (C).

## Review and analysis

- `APSP_Phase_4.ipynb` contains the mathematical explanation, source excerpts and saved figures.
- `analysis_data/reviewed_records.csv` contains 120 Phase 3 baseline and 360 official Phase 4 outcomes. `exact_witness.csv` supplies the schedule at 4,740 that contradicts the Workload claim of 4,745.5.
- `analysis_data/sensitivity_records.jsonl` contains all 38 Phase 4 retries and six comparable Phase 3 retries. Each line includes the source reference, graph, method, original owner, execution worker, settings, bounds and schedule.
- `APSP_Phase_4_Report.docx` and `.pdf` are the editable report and its export. `APSP_Presentation_E.pptx` is the editable slide deck.

From this folder, use Python 3.11 in a separate analysis environment.

```text
python -m pip install -r requirements.txt
python -m jupyterlab APSP_Phase_4.ipynb
```

Choose the same Python environment as the kernel and run all cells from this folder. Analysis reads only the three local data files. It needs no CPLEX installation or worker processes. The source references point to archived evidence and are for traceability only.

## Reading the results

Supported optima out of 120 graphs per method

| Comparison | Original | Workload | Cycle | Combined |
|---|---:|---:|---:|---:|
| Official | 86 | 100 | 75 | 100 |
| Sensitivity | 90 | 103 | 86 | 107 |

The supplementary comparison replaces only matching screening stops by graph and method. The application allowed a distance of 10⁻⁵ from an integer before rounding, up from 10⁻⁶. Final schedule checks stayed at 10⁻⁶. The 38 enhanced retries yielded 21 additional supported optima and 17 timeouts. Different laptops and slot counts limit attribution. The four-graph lead is inconclusive. Timing uses the 66 graphs supported by all four official methods.

## Reproducing the optimization runs

`implementation/solver.py` adds the bounds in `add_bounds`. The frozen `campaign.py` controller uses the protocol, assignment plan and 120 XML graphs in that folder. Keep the full checksum-verified package intact, including the original Worker 2 instructions.

**Expensive, optional Windows campaign.** Use a separate local copy on each laptop with licensed CPLEX 22.2.0.0, Python 3.11 and the dependencies in `implementation/requirements.txt`. From `implementation/`, use `python campaign.py start 1` on the first laptop and `python campaign.py start 2` on the second. Each runs 180 jobs in four slots, with a one-hour optimization limit per job. Replace `start` with `status`, `pause` or `resume` as needed. This command reproduces the official protocol only. It writes raw results separately. The supplementary comparison uses saved retries. Repeating the raw audit also requires the original worker archives and Phase 3 ledgers.

## Sources and authorship

Van Os, Geilen, Hendriks and Basten, [Optimal Resource Allocation and Periodic Scheduling](https://doi.org/10.1109/RTAS68450.2026.00015) (2026). The [APSP Toolset 1.0.2](https://github.com/TUE-EE-ES/APSP-toolset/tree/9ca72948db1526b48f63e0b614164e73d7c769f9) subset includes the [MIT license](implementation/vendor/APSP-toolset/LICENSE).

Working drafts for review. The extension and controller involved generated code. The sensitivity analysis code, editing and presentation preparation also used AI assistance. The team must supply its interpretation and conclusion and resolve permitted use with the instructor under syllabus §§10–11.
