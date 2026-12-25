"""Exercise dispatch, matched widths and stack permissions without a build."""
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import queue
import unittest
from unittest.mock import Mock, patch

import chromium_pair as pair
import plan
from ablation import options, stack_headers
from gate_status import CorrectnessGate, diagnostic_gate, gate_message, product_gate_line
from chromium_validity import LINKS, QB_STEPS, TARGETS, dry_steps, validate_result, validate_steps
from icf_choice import decide
from icf_addresses import fold_pairs, relocation_targets, symbol_addresses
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

    def test_non_gate_failure_leaves_e_and_e6_runnable(self):
        calls=[]
        notices=[]
        with patch.object(plan,"decision_path",Mock(**{"is_file.return_value":True})), patch.object(plan,"load",side_effect=[
                {"status":"RECOMMEND_E","label":"E"},{}]), patch.object(plan,"run_pair",return_value=True) as chromium:
            def step(name,_phase,_script,args,**resources):
                calls.append(name)
                self.assertFalse(resources["wait"])
                if name=="primary-B-chromium":
                    raise OSError("source staging failed")
                if name=="E6-g6-g7":
                    self.assertEqual(resources["min_gib"],17)
                    self.assertEqual(args[1],"E")
                return True
            self.assertFalse(plan.run(step,lambda:None,{},lambda *args:notices.append(args)))
        self.assertIn(("primary-B-chromium","FAIL","OSError: source staging failed"),notices)
        self.assertLess(calls.index("primary-B-tizen177"),calls.index("bolt-E"))
        self.assertLess(calls.index("safe-E-tizen177"),calls.index("E6-g6-g7"))
        chromium.assert_called_once()

    def test_correctness_gate_stops_dispatch(self):
        calls=[]
        def step(name,*_,**_kwargs):
            calls.append(name)
            raise CorrectnessGate("strip-all changed an allocated section")
        with self.assertRaises(CorrectnessGate):
            plan.run(step,lambda:None,{},lambda *_:None)
        self.assertEqual(calls,["bolt-B"])
        message="TASK245_CORRECTNESS_GATE: strip mismatch"
        self.assertIsNone(gate_message(1,[message]))
        self.assertEqual(gate_message(78,[message]),"strip mismatch")
        self.assertFalse(product_gate_line("ninja-gate","BOLT_GATE_FAILED: [Errno 2] ninja"))
        self.assertTrue(product_gate_line("ninja-gate","BOLT_GATE_FAILED: PGO Ninja check found 1 violation(s)"))

    def test_diagnostic_failure_keeps_e6_and_chromium_runnable(self):
        calls=[]
        notices=[]
        with patch.object(plan,"decision_path",Mock(**{"is_file.return_value":True})), patch.object(
            plan,"load",side_effect=[{"status":"RECOMMEND_E","label":"E"},{}]
        ), patch.object(plan,"run_pair",return_value=True) as chromium:
            def step(name,*_,**_kwargs):
                calls.append(name)
                if name=="bolt-C":
                    raise CorrectnessGate("C PT_GNU_STACK missing")
                if name=="bolt-D":
                    raise CorrectnessGate("D strip check failed")
                return True
            self.assertTrue(plan.run(step,lambda:None,{},lambda *args:notices.append(args)))
        self.assertIn(("bolt-C","EXPECTED_FAIL","C PT_GNU_STACK missing"),notices)
        self.assertIn(("bolt-D","FAIL","D strip check failed"),notices)
        self.assertLess(calls.index("safe-E-tizen177"),calls.index("bolt-D"))
        self.assertLess(calls.index("bolt-D"),calls.index("diag-startup"))
        self.assertLess(calls.index("diag-startup"),calls.index("E6-corpus"))
        chromium.assert_called_once()
        self.assertIsNone(diagnostic_gate("bolt-E","E PT_GNU_STACK missing"))

    def test_chromium_full_workload_and_required_links(self):
        self.assertTrue(set(LINKS).issubset(TARGETS))
        self.assertEqual(dry_steps("[1/3] CC obj/x.o\n[2/3] CXX obj/y.o\n[3/3] LINK a"),2)
        validate_steps(40158)
        validate_steps(41796)
        for count in (4,40157,41797):
            with self.assertRaises(ValueError):
                validate_steps(count)
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as temp:
            root=Path(temp)
            lines=[f"0\t100\t0\t{name}\t123\n" for name in LINKS]
            (root/".ninja_log").write_text("# ninja log v7\n"+"".join(lines))
            for name in LINKS:
                (root/name).write_bytes(b"elf")
            text=f"TYPE COMPILE_O steps={QB_STEPS} total_ms=99 coverage_ms=6"
            self.assertEqual(validate_result(text,root)["ewk_link_ms"],100)
            (root/LINKS[0]).unlink()
            with self.assertRaisesRegex(ValueError,"REQUIRED_LINK_MISSING"):
                validate_result(text,root)

    def test_safe_mode_and_selection_band(self):
        self.assertEqual(options("E")[:-1],options("B")[:-1])
        self.assertEqual(options("E")[-1],"-icf=safe")
        self.assertTrue(decide(1.01,(0.99,1.01)))
        self.assertFalse(decide(1.01001,(1.0,1.0)))
        self.assertFalse(decide(1.0,(1.0,0.98999)))

    def test_address_taken_all_only_evidence(self):
        original=symbol_addresses([
            "1: 000000000000000a 8 FUNC GLOBAL DEFAULT 1 taken",
            "2: 0000000000000014 8 FUNC GLOBAL DEFAULT 1 folded",
            "3: 000000000000001e 8 FUNC GLOBAL DEFAULT 1 text_only",
        ])
        relocs=relocation_targets([
            "Relocation section '.rela.text' at offset x",
            "0000017 0 R_X86_64_64 1e text_only + 0",
            "Relocation section '.rela.data' at offset y",
            "0000018 0 R_X86_64_64 a taken + 0",
        ],{value:[name] for name,value in original.items()},original)
        all_mode={"taken":100,"folded":100,"text_only":999}
        safe_mode={"taken":100,"folded":200,"text_only":999}
        examples=fold_pairs(original,all_mode,safe_mode,relocs)
        self.assertEqual([row["address_taken"] for row in examples],["taken"])
        self.assertEqual(examples[0]["folded_with"],"folded")
        self.assertEqual(fold_pairs(original,all_mode,all_mode,relocs),[])
        references=relocation_targets(["Relocation section '.rela.dyn' at offset x",
            "0000019 8 R_X86_64_RELATIVE a"],{10:["taken"]},original)
        self.assertIn("taken",references)

    def test_stdlib_queue_available(self):
        self.assertTrue(hasattr(queue,"SimpleQueue"))
        with ThreadPoolExecutor(1) as pool:
            self.assertEqual(pool.submit(int,"2").result(),2)


if __name__=="__main__":
    unittest.main()
