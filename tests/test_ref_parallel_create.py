import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from kapitan.refs.base import RefController, Revealer


class ParallelRefCreationTest(unittest.TestCase):
    def test_parallel_compile_shared_function_ref_writes_single_value(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            for run in range(20):
                refs_dir = os.path.join(tmpdir, f"run_{run}")
                os.makedirs(refs_dir)
                barrier = threading.Barrier(8)

                def compile_shared(_, target_dir=refs_dir, sync_barrier=barrier):
                    rc = RefController(target_dir)
                    rev = Revealer(rc)
                    sync_barrier.wait()
                    return rev.compile_raw("?{base64:shared/password||random:str}")

                with ThreadPoolExecutor(max_workers=8) as pool:
                    results = list(pool.map(compile_shared, range(8)))

                self.assertEqual(len(set(results)), 1)
                expected = RefController(refs_dir)[
                    "?{base64:shared/password}"
                ].compile()
                self.assertEqual(results[0], expected)
