"""Exercise dispatch, matched widths and stack permissions without a build."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import chromium_pair as pair
import plan
from ablation import stack_headers
from shared import chromium_job_memory, chromium_jobs, gib, load


class ResourcePolicy(unittest.TestCase):
    def test_job_width(self):
        self.assertEqual(chromium_jobs(3*gib-1),0)
        self.assertEqual(chromium_jobs(3*gib),2)
        self.assertEqual(chromium_jobs(8*gib),5)
        self.assertEqual(chromium_jobs(9*gib),6)
        self.assertEqual(chromium_jobs(20*gib),6)

    def test_match_after_memory_drop(self):
        state={}
        launches=[]
        samples=iter((9,8,8,8,8,8))
        with (
            TemporaryDirectory(dir=Path(__file__).resolve().parent) as path,
            patch.object(pair,"pair_path",Path(path)/"pair.json"),
            patch.object(pair,"host",side_effect=lambda:{"memory_max":next(samples)*gib})
        ):
            def step(name,_phase,_script,args,**resources):
                width=int(args[-1])
                self.assertEqual(resources["min_gib"]*gib,width*chromium_job_memory)
                launches.append((args[0],width))
                state[name]={"status":"PASS"}
                return True
            self.assertTrue(pair.run_pair(step,lambda:None,state))
        self.assertEqual(launches,[("G",6),("G",5),("B",5),("B",5),("G",5)])

    def test_lower_width_after_one_link_retry(self):
        state={}
        launched=[]
        with (
            TemporaryDirectory(dir=Path(__file__).resolve().parent) as path,
            patch.object(pair,"pair_path",Path(path)/"pair.json"),
            patch.object(pair,"host",return_value={"memory_max":20*gib})
        ):
            def step(name,_phase,_script,args,**_):
                variant,_,width=args
                launched.append((variant,width))
                fail=variant=="B"
                state[name]={"status":"FAIL" if fail else "PASS","link_memory_failure":fail}
                return not fail
            self.assertFalse(pair.run_pair(step,lambda:None,state))
            self.assertTrue(load(pair.pair_path)["link_memory_retry_used"])
        self.assertEqual(launched,[("G","6"),("B","6"),("G","5"),("B","5")])

    def test_classify_link_oom(self):
        self.assertTrue(pair.link_memory_failure([
            "FAILED: libchromium-impl.so",
            "clang: error: linker command failed due to signal (use -v to see invocation)",
            "clang: error: unable to execute command: Killed",
        ]))
        self.assertFalse(pair.link_memory_failure([
            "[754/50000] LINK tool","FAILED: file.o",
            "clang: error: unable to execute command: Killed",
        ]))
        self.assertFalse(pair.link_memory_failure([
            "FAILED: libchromium-impl.so","ld.lld: error: undefined symbol: bar",
        ]))

    def test_gnu_stack(self):
        row="GNU_STACK 0x000000 0x000000 0x000000 0x000000 0x000000 {} 0x10"
        self.assertTrue(stack_headers(row.format("RW"))["pass"])
        self.assertFalse(stack_headers(row.format("RWE"))["pass"])
        self.assertFalse(stack_headers("")["pass"])
        self.assertFalse(stack_headers("\n".join([row.format("RW")]*2))["pass"])

    def test_ready_work_runs_while_chromium_waits(self):
        calls=[]
        with patch.object(plan,"run_pair",return_value=None):
            def step(name,*_,**resources):
                calls.append(name)
                self.assertFalse(resources["wait"])
                if name=="bolt-B":
                    self.assertEqual(resources["min_gib"],17)
                if name=="E6-corpus":
                    return False
                return True
            self.assertFalse(plan.run(step,lambda:None,{}))
        self.assertEqual(calls,["bolt-B","object-B","qb-workload","E6-corpus"])


if __name__=="__main__":
    unittest.main()
