"""A failed rebuild must never leave a previous run marked PASS."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts.run_project import run_steps


class RunStatusTests(unittest.TestCase):
    def test_failure_replaces_previous_pass_and_stops_later_steps(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest=Path(directory)/'run_manifest.json'
            manifest.write_text('{"status":"PASS"}')
            with patch('scripts.run_project.subprocess.run') as run:
                def fail(*args,**kwargs):
                    self.assertEqual(json.loads(manifest.read_text())['status'],'RUNNING')
                    raise subprocess.CalledProcessError(1,args[0])
                run.side_effect=fail
                with self.assertRaises(subprocess.CalledProcessError):
                    run_steps([['first.py'],['never.py']],{},manifest)
                self.assertEqual(run.call_count,1)
            status=json.loads(manifest.read_text())
            self.assertEqual(status['status'],'FAILED')
            self.assertEqual(status['command'],['first.py'])

    def test_interrupted_rebuild_cannot_retain_previous_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest=Path(directory)/'run_manifest.json'
            manifest.write_text('{"status":"PASS"}')
            with patch('scripts.run_project.subprocess.run',side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    run_steps([['first.py']],{},manifest)
            self.assertEqual(json.loads(manifest.read_text())['status'],'FAILED')


if __name__=='__main__':
    unittest.main()
