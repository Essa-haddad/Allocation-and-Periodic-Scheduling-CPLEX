# Source of the benchmark and six solver models

These files come from **APSP Toolset**, by Roel van Os, Marc Geilen, Martijn Hendriks and Twan Basten (Electronic Systems Group, Eindhoven University of Technology). The authors published this release alongside *Optimal Resource Allocation and Periodic Scheduling*, RTAS 2026, [DOI 10.1109/RTAS68450.2026.00015](https://doi.org/10.1109/RTAS68450.2026.00015).

- [Release 1.0.2](https://github.com/TUE-EE-ES/APSP-toolset/releases/tag/1.0.2), [commit 9ca72948db1526b48f63e0b614164e73d7c769f9](https://github.com/TUE-EE-ES/APSP-toolset/tree/9ca72948db1526b48f63e0b614164e73d7c769f9). The original `LICENSE` is included (MIT).
- `benchmark/graphs/`: the 120 input graphs used in Figures 7–9. `benchmark/results.csv` and `benchmark/verification_results.csv` are the **authors’ archived measurements and verdicts**. They were not produced by our Phase 3 solver run.
- `benchmark_scaling/graphs/`: ten 30-task instances used for the paper’s scalability experiment and one extra 50-task graph from the release. `benchmark_scaling/results.csv` contains only the ten 30-task runs. The 50-task input is supplied for completeness and is excluded from paper comparisons.
- `models/`, `combinatorial_optimization_tools/` and `sdf3_python_utilities/` contain the authors’ Python formulations and utilities. Their original plot scripts, generation settings and benchmark documentation accompany the data.

This is a compact selection of the original release. It excludes duplicate input folders, screen images and large per-run model exports; the full release remains available at the link above. Use the Phase 3 notebook for this submission. Instructions in the upstream `README.md` describe the authors’ complete repository.

`SOURCE_MANIFEST.csv` lists the exact path, byte length, Git blob ID and SHA-256 digest of each of the 192 unmodified source files. These refer to the stored release bytes before any operating-system newline conversion. This note and the manifest were added for Phase 3 and are not part of the original release.
