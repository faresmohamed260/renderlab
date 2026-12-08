"""Offline qualification guard: one accepted job, no provider calls."""
import unittest
from qualification.qualify_creative_interruption import wait_for_isolated_worker

WORKER="ta-test-worker"
ONLY=[("renderlab-inference",WORKER),("renderlab-history","ta-history")]
BUSY=ONLY+[("renderlab-inference","ta-preparation")]

class GuardTests(unittest.TestCase):
    def run_guard(self, observations, verify=lambda:None, timeout=2):
        elapsed=[0.0]
        events=[]
        iterator=iter(observations)
        value=wait_for_isolated_worker(worker=WORKER,observe=lambda:next(iterator),
            verify_pending=verify,record=lambda event,**kw:events.append(event),
            clock=lambda:elapsed[0],pause=lambda seconds:elapsed.__setitem__(0,elapsed[0]+seconds),
            timeout=timeout)
        return value,events

    def test_waits_for_exact_worker_without_relaxing_guard(self):
        calls=[]
        value,events=self.run_guard([BUSY,ONLY],lambda:calls.append(True))
        self.assertEqual(value,WORKER)
        self.assertEqual(len(calls),3)
        self.assertEqual(events,["worker_observation","worker_observation"])

    def test_terminal_during_wait_rejected(self):
        calls=[]
        def verify():
            calls.append(True)
            if len(calls)==2:raise RuntimeError("Job already terminal")
        with self.assertRaisesRegex(RuntimeError,"already terminal"):
            self.run_guard([BUSY,ONLY],verify)

    def test_final_pending_recheck_required(self):
        calls=[]
        def verify():
            calls.append(True)
            if len(calls)==2:raise RuntimeError("Claim changed")
        with self.assertRaisesRegex(RuntimeError,"Claim changed"):
            self.run_guard([ONLY],verify)

    def test_wrong_worker_times_out(self):
        with self.assertRaisesRegex(RuntimeError,"before deadline"):
            self.run_guard([[("renderlab-inference","ta-other")]]*5)

    def test_unrelated_app_rejected(self):
        with self.assertRaisesRegex(RuntimeError,"Unrelated service"):
            self.run_guard([ONLY+[("unrelated","ta-other")]])

    def test_multiple_workers_time_out(self):
        with self.assertRaisesRegex(RuntimeError,"before deadline"):
            self.run_guard([BUSY]*5)

if __name__=="__main__":unittest.main()
