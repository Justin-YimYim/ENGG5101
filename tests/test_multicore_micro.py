"""Micro protocol mechanics. All generated artifacts are SYNTHETIC, not gem5 runs."""
import argparse
import ast
import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
OPS = ROOT / '.work/publish/non-spec'


class MicroTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('micro_suite', ROOT / 'run_multicore_suite.py')
        self.s = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.s)
        self.temp = tempfile.TemporaryDirectory(dir=OPS, prefix='test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def events(self, cores):
        events = []
        def add(event, tick, counts, **kw):
            events.append(dict(event=event, tick=tick, counts=counts, counter='totalInsts', **kw))
        for i in range(cores):
            add('gate', 100 + i, [100 + i] * cores, cause='workbegin', workid=i)
        add('both_ready', 99 + cores, events[-1]['counts'])
        add('switch', 200, [0] * cores)
        for i in range(cores):
            add('warmup', 300 + i, [1_000_000] * cores, cause=f'warmup_c{i}', workid=0)
        add('reset', 299 + cores, [1_000_000] * cores)
        for i in range(cores):
            add('roi', 400 + i, [6_000_000 + 100 * j for j in range(cores)], cause=f'roi_c{i}', workid=0)
        add('done', 399 + cores, events[-1]['counts'])
        return events

    def config(self, case, directory):
        # Explicitly synthetic minimal config using gem5's actual serialized names.
        cache = dict(size=32768, assoc=8, replacement_policy=dict(type='LRURP'),
                     prefetcher=None, tag_latency=2, data_latency=2, response_latency=2, mshrs=4, tgts_per_mshr=20)
        cpus, switches = [], []
        for i, w in enumerate(case['workloads']):
            binary = str(self.s.MICRO_BIN / (w + '-work'))
            cpus.append(dict(type='BaseAtomicSimpleCPU', cpu_id=i, max_insts_any_thread=0, clk_domain='system.clk_domain',
                             workload=[dict(pid=100+i, executable=binary,
                                            cmd=[binary, *self.s.MICRO_DEFS[w]], cwd=str(directory))],
                             icache=copy.deepcopy(cache), dcache=copy.deepcopy(cache)))
            switches.append(dict(type='BaseO3CPU', cpu_id=i, clk_domain='system.clk_domain'))
        policy_types = ['LRURP', 'BIPRP', 'BRRIPRP', 'SHiPPCRP', 'StreamLRURP',
                        'StreamSRRIPRP', 'StreamSRRIPRP', 'StreamBIPRP', 'StreamSHiPPCRP']
        rp = dict(type=dict(zip([p[0] for p in self.s.POLICIES+self.s.OPTIONAL_POLICIES], policy_types))[case['policy']],
                  stream_entries=256, stream_confidence=2, stream_block_bytes=64, stream_enabled=True,
                  stream_hit_feedback=case['policy']=='srrip-stream-hf', stream_ignore_clean_evict=False,
                  btp=100, num_bits=2, hit_priority=True)
        return dict(system=dict(cache_line_size=64, exit_on_work_items=True, mem_ranges=['0:4294967296'],
                    mem_mode='atomic', clk_domain=dict(clock=[500]),
                    cpu=cpus[0] if len(cpus)==1 else cpus,
                    switch_cpu=switches[0] if len(cpus)==1 else switches,
                    llc=dict(size=262144, assoc=8, mshrs=32, tgts_per_mshr=20, prefetcher=None, tag_latency=20,
                             data_latency=20, response_latency=20, replacement_policy=rp),
                    mem_ctrl=dict(dram=dict(type='DRAMInterface', tCK=1250, device_bus_width=8,
                                  devices_per_rank=8, burst_length=8, banks_per_rank=8,
                                  ranks_per_channel=2, tRCD=13750, tCL=13750, tRP=13750))))

    def fixture(self, case, output=None):
        output = output or self.root
        directory = output / case['id']
        directory.mkdir()
        cores = len(case['workloads'])
        events = self.events(cores)
        (directory/'run.log').write_text('SYNTHETIC TEST FIXTURE\n' + ''.join(
            '[WORK_ROI] '+json.dumps(e)+'\n' for e in events))
        reset = next(e for e in events if e['event']=='reset')
        stats = dict(simTicks=events[-1]['tick']-reset['tick'], finalTick=events[-1]['tick'])
        for i in range(cores):
            prefix = f'system.switch_cpu{i if cores==2 else ""}.'
            insts = events[-1]['counts'][i]-reset['counts'][i]
            stats.update({prefix+'commitStats0.numInsts': insts+100,
                          prefix+'commitStats0.numInstsNotNOP': insts,
                          prefix+'numCycles': 10_000_000,
                          prefix+'ipc': 999})  # deliberately wrong rounded IPC, never used
        self.stats_file(directory, stats)
        (directory/'config.json').write_text(json.dumps(self.config(case, directory)))
        (directory/'receipt.json').write_text(json.dumps(dict(status='complete', rc=0,
                            elapsed_seconds=1.0, timeout_seconds=1800, started='2026-12-12T00:00:00+00:00',
                            command=self.s.micro_command(case, output))))
        return directory, stats

    def stats_file(self, directory, stats):
        (directory/'stats.txt').write_text('---------- Begin Simulation Statistics ----------\n'+
            ''.join(f'{k} {v}\n' for k,v in stats.items())+
            '---------- End Simulation Statistics   ----------\n')

    def test_inventory_seed_major_and_commands(self):
        plan = self.s.micro_plan()
        self.assertEqual(len(plan), 57)
        self.assertEqual(len({c['id'] for c in plan}), 57)
        self.assertEqual([c['seed'] for c in plan], sorted(c['seed'] for c in plan))
        self.assertEqual([sum(c['kind']==k for c in plan) for k in ('paired','solo','diagnostic')], [51,3,3])
        self.assertEqual(sum(self.s.micro_preflight(c) for c in plan), 9)
        for c in plan:
            cmd=self.s.micro_command(c,self.root)
            for flag,value in [('--fast-forward','0'),('--warmup-insts','1000000'),
                               ('--max-insts','5000000'),('--mem-size','4GiB'),('--llc-mshrs','32')]:
                self.assertEqual(cmd[cmd.index(flag)+1],value)
            self.assertIn('--work-begin-roi',cmd)
            if c['policy'] not in ('bip','bip-stream','srrip'):
                self.assertEqual(c['seed'],0)

    def test_micro_dry_run_no_writes_builds_or_processes(self):
        output=io.StringIO()
        with patch.object(sys,'argv',['suite','--suite','micro','--dry-run']), \
             patch.object(Path,'mkdir',side_effect=AssertionError('write')), \
             patch.object(self.s,'micro_build',side_effect=AssertionError('build')), \
             patch.object(self.s.subprocess,'Popen',side_effect=AssertionError('process')), \
             contextlib.redirect_stdout(output):
            self.s.main()
        self.assertIn('Selected 57 of 57 planned cells; jobs=3',output.getvalue())
        self.assertEqual(output.getvalue().count('--work-begin-roi'),57)

    def test_runner_cli_marker_guard_and_original_defaults(self):
        for name in ('run_gem5.py','run_gem5_multicore.py'):
            tree=ast.parse((ROOT/name).read_text())
            nodes=[]
            for n in tree.body:
                if isinstance(n,ast.FunctionDef) and n.name in ('non_negative_int','positive_ticks'):
                    nodes.append(n)
                if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and
                        t.id in ('ALL_POLICIES','parser','args') for t in n.targets):
                    nodes.append(n)
                if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and ast.unparse(n.value.func)=='parser.add_argument':
                    nodes.append(n)
                if isinstance(n,ast.If) and ast.unparse(n.test).startswith('args.work_begin_roi and'):
                    nodes.append(n); break
            code=compile(ast.Module(body=nodes,type_ignores=[]),name,'exec')
            required=['--benchmark','stream'] if name=='run_gem5.py' else [
                '--mix-name','fixture','--bin0','/unused','--bin1','/unused','--cwd0','/tmp','--cwd1','/tmp']
            def parse(extra):
                namespace=dict(argparse=argparse,Path=Path,__doc__='test',sys=sys,
                               m5=types.SimpleNamespace(MaxTick=2**63))
                with patch.object(sys,'argv',[name,*required,*extra]): exec(code,namespace)
                return namespace['args']
            defaults=parse([])
            self.assertEqual(defaults.llc_mshrs,16 if name=='run_gem5.py' else 32)
            self.assertFalse(defaults.work_begin_roi)
            flags=['--work-begin-roi','--warmup-insts','1000000','--max-insts','5000000']
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit): parse(flags)
                with self.assertRaises(SystemExit): parse([*flags,'--fast-forward','1'])
                with self.assertRaises(SystemExit): parse([*flags,'--fast-forward','0','--warmup-insts','0'])
            self.assertTrue(parse([*flags,'--fast-forward=0']).work_begin_roi)

    def test_raw_counts_and_duplicate_atexit_dump(self):
        for case in (self.s.micro_plan()[0], self.s.micro_plan()[3]):
            directory,stats=self.fixture(case)
            original=(directory/'stats.txt').read_text()
            (directory/'stats.txt').write_text(original+original)
            self.assertEqual(self.s.micro_validate(case,self.root),stats)
            for key in ('simTicks','finalTick','system.switch_cpu'+('0' if len(case['workloads'])==2 else '')+'.commitStats0.numInsts'):
                for value in (0, float('nan'), float('inf')):
                    bad=dict(stats); bad[key]=value
                    self.stats_file(directory,bad)
                    with self.assertRaises(ValueError): self.s.micro_validate(case,self.root)
            self.stats_file(directory,stats)
            with (directory/'stats.txt').open('a') as f:
                f.write('---------- Begin Simulation Statistics ----------\n')
            with self.assertRaisesRegex(ValueError,'incomplete final ROI'): self.s.micro_validate(case,self.root)

    def test_unexpected_early_and_malformed_events(self):
        case=self.s.micro_plan()[3]
        directory,_=self.fixture(case)
        original=self.events(2)
        variants=[]
        for index in (0,1,4,5,7,8):
            events=copy.deepcopy(original); events[index]['cause']='workend'; variants.append(events)
        events=copy.deepcopy(original); events[1]['workid']=0; variants.append(events)
        events=copy.deepcopy(original); events[1]['workid']=2; variants.append(events)
        events=copy.deepcopy(original); events[4]['counts'][0]=999999; variants.append(events)
        events=copy.deepcopy(original); events[7]['counts'][0]=5999999; variants.append(events)
        variants += [original[:-1], original+[original[-1]]]
        for events in variants:
            (directory/'run.log').write_text(''.join('[WORK_ROI] '+json.dumps(e)+'\n' for e in events))
            with self.subTest(events=events),self.assertRaises(ValueError): self.s.micro_validate(case,self.root)

    def test_actual_config_validation(self):
        case=self.s.micro_plan()[3]
        directory,_=self.fixture(case)
        original=self.config(case,directory)
        for path,value in [(('system','cache_line_size'),128), (('system','llc','mshrs'),16),
                           (('system','llc','replacement_policy','type'),'BIPRP'),
                           (('system','cpu',0,'workload',0,'pid'),101),
                           (('system','cpu',1,'workload',0,'cmd'),['wrong']),
                           (('system','mem_ctrl','dram','tCK'),999)]:
            bad=copy.deepcopy(original); target=bad
            for key in path[:-1]: target=target[key]
            target[path[-1]]=value
            (directory/'config.json').write_text(json.dumps(bad))
            with self.assertRaisesRegex(ValueError,'config mismatch'): self.s.micro_validate(case,self.root)

    def test_serialized_srrip_requires_btp_100(self):
        for case in (c for c in self.s.micro_plan() if c['policy']=='srrip'):
            with self.subTest(case=case['id']):
                directory,stats=self.fixture(case)
                config=json.loads((directory/'config.json').read_text())
                # Faithful to the pinned gem5's serialized SRRIP object.
                rp=dict(type='BRRIPRP', cxx_class='gem5::replacement_policy::BRRIP',
                        name='replacement_policy', path='system.llc.replacement_policy',
                        btp=100, eventq_index=0, num_bits=2, hit_priority=True)
                config['system']['llc']['replacement_policy']=rp
                (directory/'config.json').write_text(json.dumps(config))
                self.assertEqual(self.s.micro_validate(case,self.root),stats)
                for field,value in (('btp',3), ('num_bits',3), ('hit_priority',False),
                                    ('type','RRIPRP')):
                    bad=copy.deepcopy(config)
                    bad['system']['llc']['replacement_policy'][field]=value
                    (directory/'config.json').write_text(json.dumps(bad))
                    with self.subTest(field=field),self.assertRaisesRegex(ValueError,'config mismatch'):
                        self.s.micro_validate(case,self.root)

    def args(self,output,**kw):
        args=dict(policies=None,build_micro=False,dry_run=False,resume=False,stage='preflight',
                  output=output,jobs=1,timeout_seconds=1800)
        args.update(kw)
        return argparse.Namespace(**args)

    def test_preflight_full_resume_report_and_no_overwrite(self):
        output=self.root/'run'
        def queue(cases,worker,jobs):
            for case in cases: self.fixture(case,output)
            return True
        with patch.object(self.s,'micro_check_build',return_value={'synthetic':True}), \
             patch.object(self.s,'micro_queue',side_effect=queue),contextlib.redirect_stdout(io.StringIO()):
            self.s.micro_main(self.args(output))
            meta=(output/'metadata.json').read_bytes()
            self.assertEqual(len(json.loads(meta)['plan']),57)
            self.assertFalse((output/'summary.csv').exists())
            before={p:p.read_bytes() for p in output.rglob('*') if p.is_file()}
            self.s.micro_main(self.args(output,resume=True,stage='full'))
            for p,data in before.items(): self.assertEqual(p.read_bytes(),data)
            self.assertEqual((output/'metadata.json').read_bytes(),meta)
            self.assertEqual(len((output/'summary.csv').read_text().splitlines()),58)
            self.s.micro_main(self.args(output,stage='report'))
            with self.assertRaisesRegex(ValueError,'metadata'): self.s.micro_main(self.args(output,resume=True,timeout_seconds=1))
            first=output/self.s.micro_plan()[0]['id']/'stats.txt'
            raw=first.read_bytes(); first.write_text('truncated')
            with patch.object(self.s,'micro_queue',side_effect=AssertionError('admitted after invalid artifact')):
                with self.assertRaisesRegex(ValueError,'incomplete final ROI'): self.s.micro_main(self.args(output,resume=True))
            first.write_bytes(raw)
            (output/'source/run_gem5.py').write_text('changed')
            with self.assertRaisesRegex(ValueError,'source bytes'): self.s.micro_main(self.args(output,resume=True))
        with self.assertRaises(FileExistsError): self.s.write_new(output/'metadata.json','overwrite')

    def test_missing_failed_or_truncated_resume_artifact_rejected(self):
        case=self.s.micro_plan()[3]
        directory,_=self.fixture(case)
        for name in ('stats.txt','config.json','run.log','receipt.json'):
            original=(directory/name).read_bytes(); (directory/name).unlink()
            with self.assertRaises(ValueError): self.s.micro_validate(case,self.root)
            (directory/name).write_bytes(original)
        receipt=json.loads((directory/'receipt.json').read_text()); receipt['rc']=1
        (directory/'receipt.json').write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError,'failed receipt'): self.s.micro_validate(case,self.root)

    def test_missing_references_raw_ipc_and_no_seed_pooling(self):
        plan=self.s.micro_plan(); accepted={}
        for c in plan:
            _,stats=self.fixture(c); accepted[c['id']]=stats
        rows=self.s.micro_rows(plan,accepted)
        self.assertEqual(len(rows),57)
        self.assertLess(rows[0]['c0_ipc'],1)
        self.assertEqual(rows[0]['WS'],1)
        for c in (plan[0],next(c for c in plan if c['policy']=='srrip' and c['kind']=='paired')):
            missing=dict(accepted); missing.pop(c['id'])
            with self.assertRaisesRegex(ValueError,'missing accepted'): self.s.micro_rows(plan,missing)

    def test_stop_admission_and_drain(self):
        calls=[]
        self.assertFalse(self.s.micro_queue(range(20),lambda c: calls.append(c) or False,1))
        self.assertEqual(calls,[0])
        import threading
        entered=threading.Barrier(3)
        calls=[]
        def worker(c):
            calls.append(c); entered.wait(timeout=5)
            return False
        self.assertFalse(self.s.micro_queue(range(20),worker,3))
        self.assertEqual(sorted(calls),[0,1,2])

    def test_process_timeout_kills_group_and_preserves_failure(self):
        case=self.s.micro_plan()[0]
        proc=types.SimpleNamespace(pid=12345)
        import subprocess
        from unittest.mock import Mock
        proc.wait=Mock(side_effect=[subprocess.TimeoutExpired('synthetic',1),-9])
        with patch.object(self.s.subprocess,'Popen',return_value=proc), \
             patch.object(self.s.os,'killpg') as kill,contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(self.s.micro_run_one(case,self.root,1))
        kill.assert_called_once_with(12345,self.s.signal.SIGKILL)
        receipt=json.loads((self.root/case['id']/'receipt.json').read_text())
        self.assertEqual(receipt['status'],'failed')
        self.assertEqual(receipt['error'],'cell timeout')

    def test_zero_exit_with_bad_raw_artifacts_is_failed_and_never_overwritten(self):
        case=self.s.micro_plan()[0]
        from unittest.mock import Mock
        with patch.object(self.s.subprocess,'Popen',return_value=types.SimpleNamespace(wait=Mock(return_value=0))), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(self.s.micro_run_one(case,self.root,1))
            receipt=self.root/case['id']/'receipt.json'
            original=receipt.read_bytes()
            self.assertEqual(json.loads(original)['status'],'failed')
            with self.assertRaises(FileExistsError): self.s.micro_run_one(case,self.root,1)
            self.assertEqual(receipt.read_bytes(),original)

    def test_genuine_archived_stats_parser(self):
        # Read-only genuine historical fixture, never labelled as a micro run.
        path=ROOT/'results/multicore-2c-20261208T112553Z/lbm+mcf-ship-pc/stats.txt'
        stats=self.s.parse_stats(path)
        self.assertGreater(stats['simTicks'],0)
        for i in range(2): self.assertGreater(stats[f'system.switch_cpu{i}.commitStats0.numInsts'],0)

    def test_runner_protocol_executes_with_mock_events(self):
        # Execute the actual opt-in branches with fake gem5; no simulator run.
        for cores,name in ((1,'run_gem5.py'),(2,'run_gem5_multicore.py')):
            tree=ast.parse((ROOT/name).read_text())
            branch=next(n for n in tree.body if isinstance(n,ast.If) and
                        ast.unparse(n.test)=='args.work_begin_roi' and
                        isinstance(n.body[0],ast.FunctionDef))
            code=compile(ast.Module(body=[branch],type_ignores=[]),name,'exec')
            events=self.events(cores)
            stops=[e for e in events if e['event'] in ('gate','warmup','roi')]
            for bad_index in (None,0,cores,2*cores):
                current={'tick':0,'counts':[0]*cores}; scheduled=[]; resets=[]; dumps=[]
                cpu=lambda i: types.SimpleNamespace(totalInsts=lambda:current['counts'][i],
                    scheduleInstStop=lambda thread,quota,cause:scheduled.append((i,quota,cause)))
                atomic=[cpu(i) for i in range(cores)]; detailed=[cpu(i) for i in range(cores)]
                sequence=copy.deepcopy(stops)
                if bad_index is not None: sequence[bad_index]['cause']='workend'
                iterator=iter(sequence)
                def simulate(ticks):
                    e=next(iterator); current.update(tick=e['tick'],counts=e['counts'])
                    return types.SimpleNamespace(getCause=lambda:e['cause'],getCode=lambda:e['workid'])
                def switch(system,pairs): current.update(tick=200,counts=[0]*cores)
                m5=types.SimpleNamespace(simulate=simulate,curTick=lambda:current['tick'],switchCpus=switch,
                    stats=types.SimpleNamespace(reset=lambda:resets.append(1),dump=lambda:dumps.append(1)))
                system=types.SimpleNamespace(cpu=atomic if cores==2 else atomic[0],
                                             switch_cpu=detailed if cores==2 else detailed[0])
                namespace=dict(args=argparse.Namespace(work_begin_roi=True,max_ticks=999999,
                               warmup_insts=1_000_000,max_insts=5_000_000),m5=m5,system=system,json=json,
                               active_cpus=atomic,active_cpu=atomic[0])
                with self.subTest(cores=cores,bad_index=bad_index),contextlib.redirect_stdout(io.StringIO()):
                    if bad_index is None:
                        with self.assertRaises(SystemExit) as exit_: exec(code,namespace)
                        self.assertEqual(exit_.exception.code,0)
                        self.assertEqual(len(scheduled),2*cores)
                        self.assertEqual(resets,[1]); self.assertEqual(dumps,[1])
                    else:
                        with self.assertRaises(RuntimeError): exec(code,namespace)
                        self.assertEqual(dumps,[])


if __name__ == '__main__':
    unittest.main()
