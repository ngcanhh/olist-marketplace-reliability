"""Rebuild the audited analysis from locally downloaded original CSVs."""

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]


def run_steps(steps, environment, manifest_path):
    """Invalidate any previous PASS before work starts and retain failure context."""
    state=dict(started_at_utc=datetime.now(timezone.utc).isoformat(),status='RUNNING')
    manifest_path.parent.mkdir(parents=True,exist_ok=True)
    for number,step in enumerate(steps,1):
        state.update(step=number,command=step)
        manifest_path.write_text(json.dumps(state,indent=2)+'\n')
        print(f'[{number}/{len(steps)}] {" ".join(step)}',flush=True)
        try:
            subprocess.run([sys.executable,*step],cwd=ROOT,env=environment,check=True)
        except (Exception,KeyboardInterrupt) as exc:
            state.update(status='FAILED',failed_at_utc=datetime.now(timezone.utc).isoformat(),error=type(exc).__name__)
            manifest_path.write_text(json.dumps(state,indent=2)+'\n')
            raise
    return state


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute-notebook',action='store_true',help='Also execute the public results notebook (starts a local kernel)')
    args=parser.parse_args()
    (ROOT/'work').mkdir(exist_ok=True)
    environment=dict(os.environ)
    for key,folder in {'MPLCONFIGDIR':'matplotlib','IPYTHONDIR':'ipython','JUPYTER_RUNTIME_DIR':'jupyter-runtime','JUPYTER_CONFIG_DIR':'jupyter-config'}.items():
        directory=ROOT/'work'/folder;directory.mkdir(exist_ok=True)
        environment[key]=str(directory)
    steps=[
        ['scripts/inventory_raw.py'],
        ['-m','src.audit_keys'],
        ['-m','src.audit_missing_timestamps'],
        ['scripts/build_database.py'],
        ['scripts/build_order_mart.py'],
        ['-m','src.enrichment'],
        ['-m','src.evaluation'],
        ['-m','src.reporting'],
        ['scripts/build_results_notebook.py']+(['--execute'] if args.execute_notebook else []),
        ['-m','unittest','discover','-s','tests','-v'],
    ]
    state=run_steps(steps,environment,ROOT/'outputs/run_manifest.json')
    files=sorted([*ROOT.glob('src/*.py'),*ROOT.glob('scripts/*.py'),*ROOT.glob('sql/*.sql'),
                  *ROOT.glob('tests/*.py'),*ROOT.glob('requirements*.txt'),ROOT/'config/analysis.json'])
    manifest=dict(started_at_utc=state['started_at_utc'],completed_at_utc=datetime.now(timezone.utc).isoformat(),status='PASS',
                  python=platform.python_version(),notebook_executed=args.execute_notebook,
                  packages={name:importlib.metadata.version(name) for name in ['pandas','numpy','duckdb','matplotlib']},
                  input_and_code_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
                  source_manifest_sha256=hashlib.sha256((ROOT/'outputs/source_manifest.json').read_bytes()).hexdigest())
    (ROOT/'outputs/run_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('PASS: source checksums, reconciliation, analysis and tests completed. See outputs/decision_report.html.')


if __name__=='__main__':
    main()
