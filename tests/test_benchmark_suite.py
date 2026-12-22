import unittest
from benchmark_suite import HORIZON, make_trace, PATTERNS, summarize

class SuiteTests(unittest.TestCase):
    def test_trace_seed_is_reproducible(self):
        for pattern in PATTERNS:
            self.assertEqual(make_trace(pattern, 100, 450), make_trace(pattern, 100, 450))
            self.assertNotEqual(make_trace(pattern, 100, 450), make_trace(pattern, 101, 450))

    def test_trace_is_ordered_and_bounded(self):
        for pattern in PATTERNS:
            trace = make_trace(pattern, 100, 450)
            times = [t for t, _ in trace]
            self.assertEqual(times, sorted(times))
            self.assertTrue(0 <= times[0] <= times[-1] <= HORIZON)
            self.assertEqual(len({i for _, i in trace}), len(trace))

    def test_summarize_replicates(self):
        cases = [dict(pattern='bursty', policy='adaptive', metrics=dict(requests=4, successes=4,
                  correct=3, errors=0, slo_misses=1, active_s=uptime, p95_ms=p95, starts=2))
                 for uptime, p95 in [(1.,40.), (3.,60.), (2.,50.)]]
        row = summarize(cases)['bursty']['adaptive']
        self.assertEqual(row['successes'],12)
        self.assertEqual(row['active_s'],dict(median=2.,minimum=1.,maximum=3.))
        self.assertEqual(row['p95_ms']['median'],50.)

if __name__ == '__main__':
    unittest.main()
