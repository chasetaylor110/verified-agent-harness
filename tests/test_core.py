import unittest

from verified_agent_harness import (
    LatencyLedger,
    ReadbackVerifier,
    SharedStop,
    VerificationError,
)


class SharedStopTests(unittest.TestCase):
    def test_stop_fences_old_generation(self):
        stop = SharedStop()
        generation = stop.generation
        stop.stop()
        with self.assertRaises(VerificationError):
            stop.require_current(generation)

    def test_reset_does_not_revive_old_generation(self):
        stop = SharedStop()
        generation = stop.generation
        stop.stop()
        stop.reset()
        with self.assertRaises(VerificationError):
            stop.require_current(generation)
        stop.require_current(stop.generation)


class ReadbackTests(unittest.TestCase):
    def test_exact_readback_succeeds(self):
        state = {"display": ""}
        verifier = ReadbackVerifier()
        result = verifier.execute(
            expected="49",
            action=lambda: state.update(display="49"),
            readback=lambda: state["display"],
        )
        self.assertEqual(result.value, "49")
        self.assertTrue(result.verified)

    def test_mismatch_fails_closed(self):
        verifier = ReadbackVerifier()
        with self.assertRaises(VerificationError):
            verifier.execute(
                expected="49",
                action=lambda: None,
                readback=lambda: "427",
            )

    def test_stop_during_action_blocks_completion(self):
        stop = SharedStop()
        verifier = ReadbackVerifier(stop)
        with self.assertRaises(VerificationError):
            verifier.execute(
                expected="done",
                action=stop.stop,
                readback=lambda: "done",
            )


class LatencyTests(unittest.TestCase):
    def test_empty_summary_is_unmeasured(self):
        self.assertEqual(
            LatencyLedger().summary(),
            {"count": 0, "median_ms": None, "p95_ms": None},
        )

    def test_median_and_nearest_rank_p95(self):
        ledger = LatencyLedger()
        for value in range(1, 21):
            ledger.record_ms(value)
        self.assertEqual(
            ledger.summary(),
            {"count": 20, "median_ms": 10.5, "p95_ms": 19.0},
        )

    def test_invalid_sample_rejected(self):
        with self.assertRaises(ValueError):
            LatencyLedger().record_ms(-1)


if __name__ == "__main__":
    unittest.main()
