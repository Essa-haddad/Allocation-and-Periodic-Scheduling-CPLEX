# APSP Phase 4 | Worker 2
Extract the ZIP into a new short local Windows directory. Keep it on one laptop, outside live sync if possible. Open PowerShell in the extracted directory. Use your own existing licensed IBM CPLEX Python 3.11 interpreter (prefer 3.11.17). Do not copy a virtual environment or install the Community Edition. See requirements.txt for versions. Keep the laptop plugged in with its lid open.

    $py = (Get-Command python).Source
    # Or set $py to the full python.exe path of your licensed environment.
    powershell -NoProfile -ExecutionPolicy Bypass -File .\Worker2.ps1 verify $py
    powershell -NoProfile -ExecutionPolicy Bypass -File .\Worker2.ps1 start $py
    powershell -NoProfile -ExecutionPolicy Bypass -File .\Worker2.ps1 status $py

Verification checks hashes, assignments, imports and versions. The first large solve tests the license. If startup fails, read results\official\worker-2\controller.log and slot logs. The launcher detaches four local processes. Closing the shell is safe. For a graceful pause, let active solves finish before resuming.

    powershell -NoProfile -ExecutionPolicy Bypass -File .\Worker2.ps1 pause $py
    powershell -NoProfile -ExecutionPolicy Bypass -File .\Worker2.ps1 resume $py
    powershell -NoProfile -ExecutionPolicy Bypass -File .\Worker2.ps1 export $py

Resume uses existing compatible records and requeues unfinished work after interruptions. Use the same directory. Each slot requests wakefulness only while running. Do not run this folder from two machines. When all 180 results are recorded, return Phase_4_Worker_2_Results.zip. Export is automatic and can be repeated. Keep all originals.

## Protocol
The three variants add only workload, cycle or both master inequalities to released Bounded Benders. experiments.csv fixes ownership and ordering. Historical Bounded Benders seconds only prioritize jobs. protocol.json records the shared settings. Each job uses one CPLEX thread with its default seed, 3600 seconds including enhancement work and up to 10 separate solver seconds for primal recovery. Verification checks all XML channels with decimal arithmetic. Timeouts keep their native outcome. No archive period enters the solver.

## Attribution
vendor/APSP-toolset is an unchanged subset of APSP Toolset 1.0.2 by Roel van Os, Marc Geilen, Martijn Hendriks and Twan Basten, commit 9ca72948db1526b48f63e0b614164e73d7c769f9, https://github.com/TUE-EE-ES/APSP-toolset . MIT license included. Paper DOI 10.1109/RTAS68450.2026.00015. The Phase 4 additions are in solver.py and campaign.py. The original reader keeps the last parallel channel. Our cycle bound uses the minimum depth and validation checks every channel.
