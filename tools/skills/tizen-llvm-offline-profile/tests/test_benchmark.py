import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import benchmark
import benchmark_statistics


class BenchmarkTests(unittest.TestCase):
    def test_cpu_list_and_rotation(self):
        self.assertEqual(benchmark.cores("1,4-5", {1, 4, 5}), [1, 4, 5])
        with self.assertRaisesRegex(ValueError,"distinct"):
            benchmark.cores("1,1",{1})
        with self.assertRaises(ValueError):
            benchmark.cores("1-9",{1, 4, 5})
        self.assertEqual(benchmark.rotation(["V0","V1","V3"],2),["V3","V0","V1"])

    def test_corpus_rejects_training_identity_source_or_bytes(self):
        with tempfile.TemporaryDirectory() as name:
            path=Path(name)/"sample.i"
            path.write_bytes(b"int i;")
            row={"path":str(path),"id":"id","package":"pkg","source":"file.c",
                 "bytes":6,"sha256":benchmark.digest(path),"flags":["-O2"],
                 "language":"c","size_band":"small"}
            original={"id":"train","package":"pkg","source":"train.c","sha256":"other"}
            benchmark.validate_inputs([row],[original])
            for overlap in ({"id":"id"},{"source":"file.c"},{"sha256":row["sha256"]}):
                with self.subTest(overlap=overlap), self.assertRaisesRegex(ValueError,"Training overlap"):
                    benchmark.validate_inputs([row],[{**original,**overlap}])

    def test_original_object_differs_even_if_secondary_filter_matches(self):
        with tempfile.TemporaryDirectory() as name:
            directory=Path(name)
            first,second=directory/"a",directory/"b"
            first.write_bytes(b"old")
            second.write_bytes(b"new")
            filt=directory/"filter"
            filt.write_text("#!/bin/sh\nprintf same > \"$3\"\n")
            filt.chmod(0o755)
            result=benchmark.compare_objects({"path":first},{"path":second},str(filt))
            self.assertEqual(result,{"status":"DIFFERENT","without_command_line":"IDENTICAL"})

    @unittest.skipUnless(shutil.which("taskset") and shutil.which("timeout"),"requires Linux affinity tools")
    def test_run_and_pair_with_stable_paths(self):
        with tempfile.TemporaryDirectory() as name:
            p=Path(name)
            source=p/"input.i"
            source.write_bytes(b"int i;")
            input_row={"path":str(source),"id":"held","package":"pkg","source":"file.c",
                       "bytes":6,"sha256":benchmark.digest(source),"flags":["-O2"],
                       "language":"c","size_band":"small"}
            variants={}
            for v in ("V1D","V3D"):
                root=p/v
                root.mkdir()
                (root/"lib").mkdir()
                loader=root/"loader"
                loader.write_text("#!/bin/sh\nfor last do :; done\nprintf '%s' \"$*\" > \"$last\"\n")
                loader.chmod(0o755)
                compiler=root/"clang"
                compiler.write_bytes(v.encode())
                variants[v]={"root":str(root),"clang":str(compiler),"loader":str(loader),
                             "library_path":[str(root/"lib")],"sha256":benchmark.digest(compiler),
                             "loader_sha256":benchmark.digest(loader)}
            config={"variants":variants,"inputs":[input_row],"baseline":"V1D",
                    "training":[{"id":"train","source":"train.c","package":"pkg","sha256":"other"}],
                    "tools":{k:shutil.which(k) for k in ("taskset","timeout")}}
            out=p/"run"
            self.assertTrue(benchmark.run(config,out,[min(os.sched_getaffinity(0))],2,5))
            rows=[json.loads((out/f"round-{i:02d}.json").read_text()) for i in (1,2)]
            self.assertEqual(rows[1]["order"],["V3D","V1D"])
            for row in rows:
                self.assertEqual(row["comparisons"][0]["status"],"IDENTICAL")
            stats=benchmark_statistics.summarize(rows,[input_row],[("V3D","V1D")])
            self.assertEqual(stats["pairs"]["V3D/V1D"]["groups"]["all"]["valid_round_pairs"],2)
            self.assertNotEqual(stats["max_rss_bytes"]["V3D"],0)
            self.assertEqual(benchmark_statistics.top_inputs(rows,config,1)["inputs"],[input_row])

    def test_tu_pairing_weights_tus_equally(self):
        ids=[{"id":"fast","language":"c","size_band":"small"},
             {"id":"slow","language":"c++","size_band":"large"}]
        def measure(value, ident):
            return {"tu":ident,"cpu_usec":value,"status":"PASS","max_rss_bytes":100}
        def batches(left,right):
            return {"variants":{name:{"measurements":[measure(f,"fast"),measure(s,"slow")],
                                    "wall_seconds":1} for name,(f,s) in (("V0",left),("V1",right))}}
        result=benchmark_statistics.summarize(
            [batches((10,1000),(5,2000)),batches((20,2000),(10,4000))],ids,[("V1","V0")])
        main=result["pairs"]["V1/V0"]["groups"]["all"]
        self.assertAlmostEqual(main["ratio"],1)
        self.assertEqual(main["p"],1)
        self.assertEqual(result["pairs"]["V1/V0"]["groups"]["large"]["ratio"],2)


if __name__=="__main__":
    unittest.main()
