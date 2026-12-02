"""No-GPU tests for the gateway's durable submission contract."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
import gateway
import submission_keys

JOB = "12345678-1234-1234-1234-123456789abc"

class SubmitTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (gateway.PROXY, gateway.TOKEN, gateway.RECEIPTS, submission_keys.CLAIMS, gateway.CLAIMS)
        submission_keys.CLAIMS = Path(self.tmp.name) / "keys"
        gateway.CLAIMS = submission_keys.CLAIMS
        gateway.RECEIPTS = Path(self.tmp.name) / "receipts"
        gateway.TOKEN = "test-only"
        self.submits = 0
        self.commits = 0
        self.holds = []
        self.fail_commit = False
        self.fail_hold = False
        async def upstream(request):
            self.submits += 1
            await request.json()
            await asyncio.sleep(0.05)
            return web.json_response({"id": JOB, "status": "queued", "outputs": []}, status=201)
        upstream_app = web.Application()
        upstream_app.router.add_post("/api/v2/jobs", upstream)
        self.upstream = TestServer(upstream_app)
        await self.upstream.start_server()
        gateway.PROXY = str(self.upstream.make_url("")).rstrip("/")
        await self.start_gateway()

    async def start_gateway(self):
        def commit():
            self.commits += 1
            if self.fail_commit:
                raise RuntimeError("simulated failure")
        def spawn_hold(job_id):
            if self.fail_hold:
                raise RuntimeError("simulated hold failure")
            self.holds.append(job_id)
        self.client = TestClient(TestServer(gateway.make_app(commit, spawn_hold)))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        await self.upstream.close()
        gateway.PROXY, gateway.TOKEN, gateway.RECEIPTS, submission_keys.CLAIMS, gateway.CLAIMS = self.old
        self.tmp.cleanup()

    async def submit(self, key=None):
        h = {"Authorization": "Bearer test-only"}
        if key is not None:
            h["Idempotency-Key"] = key
        async with self.client.post("/api/v2/jobs", json={"workflow": {}}, headers=h) as res:
            return res.status, await res.json()

    async def test_concurrent_duplicate(self):
        results = await asyncio.gather(self.submit("same-key"), self.submit("same-key"))
        self.assertEqual(sorted(r[0] for r in results), [201, 422])
        duplicate = next(r[1] for r in results if r[0] == 422)
        self.assertEqual(duplicate["error"]["code"], "idempotency_key_reuse")
        self.assertEqual(duplicate["error"]["details"]["job_id"], JOB)
        self.assertEqual(self.submits, 1)
        self.assertEqual(self.holds, [JOB])

    async def test_restarted_gateway_rejects_key(self):
        self.assertEqual((await self.submit("restart-key"))[0], 201)
        await self.client.close()
        await self.start_gateway()
        self.assertEqual((await self.submit("restart-key"))[0], 422)
        self.assertEqual(self.submits, 1)

    async def test_commit_failure_is_fail_closed(self):
        self.fail_commit = True
        self.assertEqual((await self.submit("commit-fail"))[0], 503)
        self.assertEqual(self.submits, 0)
        self.fail_commit = False
        self.fail_hold = False
        self.assertEqual((await self.submit("commit-fail"))[0], 422)
        self.assertEqual(self.submits, 0)

    async def test_hold_setup_failure_never_resubmits(self):
        self.fail_hold = True
        status, response = await self.submit("hold-failed")
        self.assertEqual(status, 503)
        self.assertEqual(response["error"]["details"]["job_id"], JOB)
        self.fail_hold = False
        status, response = await self.submit("hold-failed")
        self.assertEqual(status, 422)
        self.assertEqual(response["error"]["details"]["job_id"], JOB)
        self.assertEqual(self.submits, 1)

    async def test_distinct_keys_are_intentional_submissions(self):
        self.assertEqual((await self.submit("action-1"))[0], 201)
        self.assertEqual((await self.submit("action-2"))[0], 201)
        self.assertEqual(self.submits, 2)

    async def test_missing_key(self):
        self.assertEqual((await self.submit())[0], 422)
        self.assertEqual(self.submits, 0)

    async def test_reserved_key_cannot_resubmit(self):
        submission_keys.reserve("uncertain")
        self.assertEqual((await self.submit("uncertain"))[0], 422)
        self.assertEqual(self.submits, 0)

if __name__ == "__main__":
    unittest.main()
