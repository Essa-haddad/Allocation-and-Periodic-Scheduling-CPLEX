# APSP Phase 4 — Lower bounds for Bounded Benders

The master minimizes the repetition period. Phase 4 adds a workload inequality per processor (A), a lower bound from dependency cycles (B), or both (C).

## Review and analysis

- `APSP_Phase_4.ipynb` contains the mathematical explanation, source excerpts and saved figures.
- `analysis_data/` contains 480 reviewed records (120 baseline and 360 enhanced) and the exact schedule supporting the 4,740 correction. The `record` column identifies archived originals and is never opened by the notebook.
- `APSP_Phase_4_Report.docx` and `.pdf` are the editable report and its export. `APSP_Presentation.pptx` is the editable slide deck.

From this folder, use Python 3.11 in a separate analysis environment.

```text
python -m pip install -r requirements.txt
python -m jupyterlab APSP_Phase_4.ipynb
```

Run the notebook in order with the same environment. It reads the two CSVs without calling CPLEX. Counts use `reviewed_outcome`, which retains the feasible 4,745.5 workload result as a contradicted claim. The original worker archives and Phase 3 ledgers are needed only to repeat the independent raw-record audit.

## Reproducing the optimization runs

`implementation/solver.py` adds the bounds in `add_bounds`. The frozen `campaign.py` controller uses the protocol, assignment plan and 120 XML graphs in that folder. Keep the full checksum-verified package intact, including the original Worker 2 instructions.

**Expensive, optional Windows campaign.** Use a separate local copy on each laptop with licensed CPLEX 22.2.0.0, Python 3.11 and the dependencies in `implementation/requirements.txt`. From `implementation/`, use `python campaign.py start 1` on the first laptop and `python campaign.py start 2` on the second. Each runs 180 jobs in four slots, with a one-hour optimization limit per job. Replace `start` with `status`, `pause` or `resume` as needed. New runs produce raw classifications and do not update the reviewed CSVs.

## Sources and authorship

Van Os, Geilen, Hendriks and Basten, [Optimal Resource Allocation and Periodic Scheduling](https://doi.org/10.1109/RTAS68450.2026.00015) (2026). The [APSP Toolset 1.0.2](https://github.com/TUE-EE-ES/APSP-toolset/tree/9ca72948db1526b48f63e0b614164e73d7c769f9) subset includes the [MIT license](implementation/vendor/APSP-toolset/LICENSE).

Working drafts for review. The extension and controller involved generated code. Analysis, editing and presentation preparation used AI assistance. The team must supply its interpretation and conclusion and resolve permitted use with the instructor under syllabus §§10–11.
