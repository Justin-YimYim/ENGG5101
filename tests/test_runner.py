"""Stdlib CLI/overlay tests. Mock fixtures are mechanics-only, never simulator results."""
import ast
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PUBLISH = ROOT / '.work/publish'


class SuiteTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('suite', ROOT / 'run_multicore_suite.py')
        self.suite = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.suite)

    def dry_run(self, *args):
        output = io.StringIO()
        with patch.object(sys, 'argv', ['run_multicore_suite.py', '--dry-run', *args]), \
             patch.object(Path, 'mkdir', side_effect=AssertionError('dry-run wrote output')), \
             patch.object(self.suite.subprocess, 'run', side_effect=AssertionError('dry-run launched a process')), \
             patch.object(self.suite.concurrent.futures, 'ThreadPoolExecutor',
                          side_effect=AssertionError('dry-run launched workers')), \
             contextlib.redirect_stdout(output):
            self.suite.main()
        return output.getvalue()

    def test_default_panel_and_saved_run_mix_windows(self):
        output = self.dry_run()
        labels = ['lru', 'bip', 'srrip', 'ship-pc', 'lru-stream',
                  'srrip-stream', 'srrip-stream-hf']
        self.assertEqual([p[0] for p in self.suite.POLICIES], labels)
        self.assertEqual(output.count(' / '), 21)
        self.assertIn('Selected 21 cases; jobs=12', output)
        self.assertNotIn(' / bip-stream:', output)
        self.assertNotIn(' / ship-pc-stream:', output)
        self.assertEqual([(m['name'], m['ff'], m['warmup'], m['roi']) for m in self.suite.MIXES], [
            ('lbm+omnetpp', 150_000_000, 5_000_000, 20_000_000),
            ('lbm+mcf', 500_000_000, 5_000_000, 20_000_000),
            ('lbm+xz', 160_000_000, 5_000_000, 20_000_000)])

    def test_opt_in_selection_and_jobs(self):
        output = self.dry_run('--policies', 'bip-stream', 'ship-pc-stream', '--jobs', '1')
        self.assertEqual(output.count(' / '), 6)
        self.assertIn('Selected 6 cases; jobs=1', output)
        self.assertNotIn('--hit-feedback', output)
        self.assertNotIn('--ignore-clean-evict', output)
        self.assertIn('lbm+xz / ship-pc-stream:', output)

    def test_invalid_selection_and_jobs(self):
        for args in [('--policies', 'unknown'), ('--jobs', '0')]:
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    self.dry_run(*args)
                self.assertEqual(error.exception.code, 2)

    def test_actual_selection_requires_srrip_before_mkdir_or_launch(self):
        for labels in [('bip-stream',), ('bip-stream', 'ship-pc-stream')]:
            error_output = io.StringIO()
            with self.subTest(labels=labels), \
                 patch.object(sys, 'argv', ['suite', '--policies', *labels]), \
                 patch.object(Path, 'mkdir', side_effect=AssertionError('created output')), \
                 patch.object(self.suite.subprocess, 'run', side_effect=AssertionError('launched process')), \
                 patch.object(self.suite.concurrent.futures, 'ThreadPoolExecutor',
                              side_effect=AssertionError('launched workers')), \
                 contextlib.redirect_stderr(error_output):
                with self.assertRaises(SystemExit) as error:
                    self.suite.main()
                self.assertEqual(error.exception.code, 2)
                self.assertIn('must include srrip', error_output.getvalue())

    def roi_fixture(self):
        # Synthetic numbers exercise validation/normalization mechanics only.
        PUBLISH.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(prefix='suite-roi-', dir=PUBLISH)
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        policies = [self.suite.POLICIES[2], self.suite.OPTIONAL_POLICIES[0]]
        results = []
        for mix in self.suite.MIXES:
            for label, _, _ in policies:
                run_dir = root / f"{mix['name']}-{label}"
                run_dir.mkdir()
                stats = {'simTicks': 1000.0}
                for core in range(2):
                    prefix = f'system.switch_cpu{core}.'
                    stats.update({prefix + 'commitStats0.numInsts': float(mix['roi']),
                                  prefix + 'numCycles': float(mix['roi']),
                                  prefix + 'ipc': 1.0})
                self.write_roi(run_dir, stats)
                results.append((mix, label, 0, run_dir))
        return root, policies, results

    def write_roi(self, run_dir, stats):
        (run_dir / 'stats.txt').write_text(
            '---------- Begin Simulation Statistics ----------\n' +
            ''.join(f'{key} {value}\n' for key, value in stats.items()) +
            '---------- End Simulation Statistics   ----------\n')

    def test_statistics_delimiter_horizontal_whitespace(self):
        _, policies, results = self.roi_fixture()
        for mix, label, _, run_dir in results[:2]:
            path = run_dir / 'stats.txt'
            original = path.read_text()
            expected = self.suite.parse_stats(path)
            for before, after in [(' ', '   '), (' ', ' '), ('   ', '     '),
                                  ('\t', '\t'), (' \t ', '\t  ')]:
                with self.subTest(case=run_dir.name, before=before, after=after):
                    text = original
                    for marker, spacing in [('Begin', ' '), ('End', '   ')]:
                        text = text.replace(
                            f'---------- {marker} Simulation Statistics{spacing}----------',
                            f'----------{before}{marker} Simulation Statistics{after}----------')
                    path.write_text(text)
                    parsed = self.suite.validated_stats(results, self.suite.MIXES, policies)
                    self.assertEqual(parsed[(mix['name'], label)], expected)
            path.write_text(original)

    def test_absent_or_truncated_end_marker_rejected(self):
        _, policies, results = self.roi_fixture()
        for _, _, _, run_dir in results[:2]:
            path = run_dir / 'stats.txt'
            original = path.read_text()
            body = original.removesuffix('---------- End Simulation Statistics   ----------\n')
            for ending in ('', '---------- End Simulation Stat',
                           '---------- End Simulation Statistics   ',
                           '---------- End Simulation Statistics\n----------'):
                for earlier in ('', original):
                    with self.subTest(case=run_dir.name, ending=ending, earlier=bool(earlier)):
                        path.write_text(earlier + body + ending)
                        with self.assertRaisesRegex(ValueError, 'incomplete final ROI'):
                            self.suite.validated_stats(results, self.suite.MIXES, policies)
            path.write_text(original)

    def test_missing_or_failed_selected_cases_rejected(self):
        _, policies, results = self.roi_fixture()
        for index, (mix, label, _, run_dir) in enumerate(results):
            for failure in ('missing-result', 'failed-worker', 'missing-stats'):
                with self.subTest(mix=mix['name'], policy=label, failure=failure):
                    cases = results.copy()
                    original = (run_dir / 'stats.txt').read_bytes()
                    if failure == 'missing-result':
                        cases.pop(index)
                    elif failure == 'failed-worker':
                        cases[index] = (mix, label, 1, run_dir)
                    else:
                        (run_dir / 'stats.txt').unlink()
                    try:
                        with self.assertRaisesRegex(ValueError, re.escape(f"{mix['name']} / {label}")):
                            self.suite.validated_stats(cases, self.suite.MIXES, policies)
                    finally:
                        (run_dir / 'stats.txt').write_bytes(original)

    def test_malformed_raw_roi_rejected_for_reference_and_other_policies(self):
        _, policies, results = self.roi_fixture()
        for _, label, _, run_dir in results[:2]:
            valid = self.suite.parse_stats(run_dir / 'stats.txt')
            for key in valid:
                invalid = [None, float('nan'), float('inf'), -float('inf'), 0, -1, 'invalid']
                if key.endswith('numInsts'):
                    invalid.append(self.suite.MIXES[0]['roi'] - 1)
                for value in invalid:
                    with self.subTest(policy=label, key=key, value=value):
                        stats = dict(valid)
                        if value is None:
                            del stats[key]
                        else:
                            stats[key] = value
                        self.write_roi(run_dir, stats)
                        with self.assertRaisesRegex(ValueError, re.escape(key)):
                            self.suite.validated_stats(results, self.suite.MIXES, policies)
            self.write_roi(run_dir, valid)

    def test_incomplete_final_block_cannot_reuse_an_earlier_valid_block(self):
        _, policies, results = self.roi_fixture()
        for _, _, _, run_dir in results[:2]:
            path = run_dir / 'stats.txt'
            original = path.read_text()
            for text in ('', 'simTicks 1000\n', original +
                         '---------- Begin Simulation Statistics ----------\nsimTicks 1\n'):
                with self.subTest(case=run_dir.name, text=text):
                    path.write_text(text)
                    with self.assertRaisesRegex(ValueError, 'incomplete final ROI'):
                        self.suite.validated_stats(results, self.suite.MIXES, policies)
            path.write_text(original)

    def test_summary_gate_preserves_raw_outputs_and_valid_normalization(self):
        for failed in (True, False):
            root, _, results = self.roi_fixture()
            if failed:
                mix, label, _, run_dir = results[0]
                results[0] = (mix, label, 1, run_dir)
            raw = {run_dir: (run_dir / 'stats.txt').read_bytes()
                   for _, _, _, run_dir in results}
            lookup = {(result[0]['name'], result[1]): result for result in results}
            output, errors = io.StringIO(), io.StringIO()
            with self.subTest(failed=failed), \
                 patch.object(self.suite, 'ROOT', root), \
                 patch.object(sys, 'argv', ['suite', '--policies', 'srrip', 'bip-stream']), \
                 patch.object(self.suite, 'run_one', side_effect=lambda m, label, *args:
                              lookup[(m['name'], label)]) as worker, \
                 patch.object(self.suite.subprocess, 'run', side_effect=AssertionError('launched process')), \
                 contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                if failed:
                    with self.assertRaises(SystemExit) as error:
                        self.suite.main()
                    self.assertEqual(error.exception.code, 1)
                    self.assertIn('srrip: worker failed', errors.getvalue())
                    self.assertIn('raw outputs preserved', errors.getvalue())
                    self.assertNotIn('SUMMARY TABLE', output.getvalue())
                else:
                    self.suite.main()
                self.assertEqual(worker.call_count, len(results))
                summaries = list(root.glob('results/*/summary.csv'))
                self.assertEqual(len(summaries), 0 if failed else 1)
                if not failed:
                    with summaries[0].open() as stream:
                        rows = list(self.suite.csv.DictReader(stream))
                    self.assertEqual(len(rows), len(results))
                    for row in rows:
                        for key in ('c0_vs_srrip', 'c1_vs_srrip', 'sum_vs_srrip', 'ws_vs_srrip'):
                            self.assertEqual(row[key], '1.0')
                for run_dir, contents in raw.items():
                    self.assertEqual((run_dir / 'stats.txt').read_bytes(), contents)

    def test_runner_flag_guards_static(self):
        # Narrow static checks make no claim about real simulator execution.
        expected = ast.dump(ast.parse(
            'args.policy in ("bip-stream", "ship-pc-stream") and '
            '(args.hit_feedback or args.ignore_clean_evict)', mode='eval').body)
        for name in ('run_gem5.py', 'run_gem5_multicore.py'):
            with self.subTest(runner=name):
                tree = ast.parse((ROOT / name).read_text())
                policies = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                                and any(isinstance(t, ast.Name) and t.id == 'ALL_POLICIES'
                                        for t in n.targets))
                self.assertIn('bip-stream', ast.literal_eval(policies))
                self.assertIn('ship-pc-stream', ast.literal_eval(policies))
                guard = next(n for n in tree.body if isinstance(n, ast.If)
                             and ast.dump(n.test) == expected)
                call = guard.body[0].value
                self.assertEqual(ast.unparse(call.func), 'parser.error')
                self.assertIn('unsupported', ast.unparse(call))
                self.assertLess(tree.body.index(guard), next(
                    i for i, n in enumerate(tree.body) if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id in ('binary', 'bin0') for t in n.targets)))


class SetupTest(unittest.TestCase):
    def setUp(self):
        PUBLISH.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix='setup-fixture-', dir=PUBLISH)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copy2(ROOT / 'setup_and_run.sh', self.root)
        shutil.copytree(ROOT / 'stream-policies', self.root / 'stream-policies',
                        ignore=shutil.ignore_patterns('__pycache__'))
        (self.root / 'tests').mkdir()
        for name in ('ship_rp.test.cc', 'stream_policies.test.cc'):
            shutil.copy2(ROOT / 'tests' / name, self.root / 'tests' / name)
        (self.root / 'patches').mkdir()
        shutil.copy2(ROOT / 'patches/ship-pr3781.patch', self.root / 'patches')
        self.dst = self.root / '.work/gem5/src/mem/cache/replacement_policies'
        self.dst.mkdir(parents=True)
        (self.dst / 'SConscript').write_text("# upstream registration\nSource('unrelated.cc')\n")
        # Synthesize upstream hunk contexts at the patch's real line offsets.
        # No local gem5 checkout, network, Git mutation, or compiler is needed.
        lines = [f'// fixture original line {i}\n' for i in range(1, 121)]
        lines[0] = '// Copyright fixture upstream; keep this notice.\n'
        index = 0
        for line in (ROOT / 'patches/ship-pr3781.patch').read_text().splitlines(True)[2:]:
            if line.startswith('@@'):
                index = int(re.match(r'@@ -(\d+)', line)[1]) - 1
            elif line.startswith((' ', '-')):
                lines[index] = line[1:]
                index += 1
        self.upstream = ''.join(lines)
        (self.root / 'upstream.cc').write_text(self.upstream)
        (self.dst / 'ship_rp.cc').write_text(self.upstream)
        revision = re.search(r'^sha=(\w+)$', (ROOT / 'setup_and_run.sh').read_text(), re.M)[1]
        mockbin = self.root / 'mockbin'
        mockbin.mkdir()
        git = mockbin / 'git'
        git.write_text('''#!/usr/bin/env python3
import os, pathlib, sys
root = pathlib.Path(os.environ['FIXTURE_ROOT'])
args = sys.argv[1:]
with (root / 'git-calls').open('a') as log:
    log.write(' '.join(args) + '\\n')
if args[:2] != ['-C', str(root / '.work/gem5')]:
    sys.exit('unexpected Git operation')
if args[2:] == ['rev-parse', '--show-toplevel']:
    print(root / '.work/gem5')
elif args[2:] == ['rev-parse', 'HEAD']:
    print(os.environ['FIXTURE_REVISION'])
elif args[2:] == ['show', 'HEAD:src/mem/cache/replacement_policies/ship_rp.cc']:
    sys.stdout.write((root / 'upstream.cc').read_text())
else:
    sys.exit('unexpected Git operation')
''')
        git.chmod(0o755)
        for cmd in ('apt-get', 'sudo', 'scons', 'gcc', 'g++', 'docker'):
            stub = mockbin / cmd
            stub.write_text('#!/bin/sh\nprintf "%s\\n" "$0" >> "$FIXTURE_ROOT/forbidden-call"\nexit 99\n')
            stub.chmod(0o755)
        self.env = dict(os.environ, PATH=str(mockbin) + os.pathsep + os.environ['PATH'],
                        FIXTURE_ROOT=str(self.root), FIXTURE_REVISION=revision,
                        PYTHONDONTWRITEBYTECODE='1')

    def run_setup(self, *args, expected=0):
        result = subprocess.run(['bash', str(self.root / 'setup_and_run.sh'), *args],
                                cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        self.assertFalse((self.root / 'forbidden-call').exists())
        self.assertFalse((self.root / 'results').exists())
        self.assertFalse((self.root / '.work/bin').exists())
        return result

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.dst.iterdir() if p.is_file()}

    def test_prepare_is_offline_idempotent_and_registers_production_tests(self):
        for policy in ('bip-stream', 'ship-pc-stream'):
            self.run_setup('--prepare-only', '--policy', policy)
        first = self.snapshot()
        times = {p.name: p.stat().st_mtime_ns for p in self.dst.iterdir()}
        self.run_setup('--prepare-only')
        self.assertEqual(first, self.snapshot())
        self.assertEqual(times, {p.name: p.stat().st_mtime_ns for p in self.dst.iterdir()})
        ship = (self.dst / 'ship_rp.cc').read_text()
        self.assertIn('!casted_replacement_data->wasReReferenced()', ship)
        self.assertIn('SHCT[casted_replacement_data->getSignature()]++;', ship)
        self.assertTrue(ship.startswith('// Copyright fixture upstream;'))
        for name in ('ship_rp.test.cc', 'stream_policies.test.cc'):
            self.assertEqual((self.dst / name).read_bytes(), (ROOT / 'tests' / name).read_bytes())
        registration = (self.dst / 'SConscript').read_text()
        self.assertIn("Source('unrelated.cc')", registration)
        self.assertEqual(registration.count("../../../sim/bufval.cc"), 2)
        self.assertIn("GTest('ship_rp.test'", registration)
        self.assertIn("GTest('stream_policies.test'", registration)
        self.assertIn("'../../../sim/tags.cc'", registration)
        self.assertIn("'StreamBIPRP', 'StreamSHiPPCRP'", registration)

    def test_conflict_preflight_and_explicit_managed_update(self):
        target = self.dst / 'stream_training.cc'
        target.write_text('// old managed policy\n')
        script = self.dst / 'SConscript'
        script.write_text(script.read_text() + '\n# BEGIN ENGG5101 STREAM POLICIES\n'
                          "Source('stream_training.cc')\n# END ENGG5101 STREAM POLICIES\n# keep suffix\n")
        before = self.snapshot()
        result = self.run_setup('--prepare-only', expected=1)
        self.assertIn('--update-overlay', result.stderr)
        self.assertEqual(before, self.snapshot())
        (self.dst / 'unrelated.cc').write_text('// keep unrelated bytes\n')
        self.run_setup('--prepare-only', '--update-overlay')
        self.assertEqual(target.read_bytes(), (ROOT / 'stream-policies/stream_training.cc').read_bytes())
        self.assertEqual((self.dst / 'unrelated.cc').read_text(), '// keep unrelated bytes\n')
        self.assertTrue(script.read_text().endswith('# keep suffix\n'))

    def test_unexpected_ship_target_fails_even_with_update(self):
        (self.dst / 'ship_rp.cc').write_text(self.upstream + '// unexpected edit\n')
        before = self.snapshot()
        result = self.run_setup('--prepare-only', '--update-overlay', expected=1)
        self.assertIn('Unexpected SHiP target', result.stderr)
        self.assertEqual(before, self.snapshot())

    def test_detector_overlay_update_copies_unchanged_main_source(self):
        (self.dst / 'stream_detector.hh').write_text('// different detector\n')
        before = self.snapshot()
        self.run_setup('--prepare-only', expected=1)
        self.assertEqual(before, self.snapshot())
        source = (ROOT / 'stream-policies/stream_detector.hh').read_bytes()
        self.run_setup('--prepare-only', '--update-overlay')
        self.assertEqual((self.dst / 'stream_detector.hh').read_bytes(), source)
        self.assertEqual((ROOT / 'stream-policies/stream_detector.hh').read_bytes(), source)

    def test_symlink_refused_even_with_update(self):
        (self.dst / 'stream_training.cc').symlink_to(self.root / 'upstream.cc')
        result = self.run_setup('--prepare-only', '--update-overlay', expected=1)
        self.assertIn('Invalid overlay destination', result.stderr)
        self.assertEqual((self.root / 'upstream.cc').read_text(), self.upstream)

    def test_unmarked_registration_refused(self):
        (self.dst / 'SConscript').write_text("Source('stream_bip_rp.cc')\n")
        before = self.snapshot()
        self.run_setup('--prepare-only', '--update-overlay', expected=1)
        self.assertEqual(before, self.snapshot())

    def test_prepare_never_downloads_or_installs(self):
        self.run_setup('--prepare-only', '--install-deps', expected=1)
        shutil.rmtree(self.root / '.work/gem5')
        result = self.run_setup('--prepare-only', expected=1)
        self.assertIn('no download performed', result.stderr)
        self.assertFalse((self.root / 'git-calls').exists())

    def test_help_runs_without_preparing(self):
        result = self.run_setup('--help')
        self.assertIn('--prepare-only', result.stdout)
        self.assertIn('original 12 combinations', result.stdout)
        self.assertFalse((self.root / 'git-calls').exists())


if __name__ == '__main__':
    unittest.main()
