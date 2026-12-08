import ssl
import unittest
from urllib.error import URLError
from qualification.read_transport import read_with_retry, ReadUnavailable

PATH="/v1/jobs/"+"a"*32
HEAD={"X-Content-Type-Options":"nosniff"}
OK=(200,b'{"id":"original"}',HEAD)

class ReadTransportTests(unittest.TestCase):
    def run_read(self, outcomes, path=PATH, **kwargs):
        calls=[]
        waits=[]
        def call(p):
            calls.append(p)
            item=outcomes[len(calls)-1]
            if isinstance(item,Exception):
                raise item
            return item
        try:
            result=read_with_retry(call,path,pause=waits.append,**kwargs)
            return result,calls,waits
        finally:
            self.calls=calls
            self.waits=waits

    def test_gateway_network_and_malformed_success(self):
        result,calls,waits=self.run_read([(503,b"gateway",{}),ConnectionResetError(),(200,b"html",{}),OK])
        self.assertEqual(result,(200,{"id":"original"}))
        self.assertEqual(calls,[PATH]*4)
        self.assertEqual(waits,[.5,1,2])

    def test_definitive_errors_not_retried(self):
        for code in (400,401,403,404,409,429):
            result,calls,waits=self.run_read([(code,b'{"error":"denied"}',HEAD),OK])
            self.assertEqual(result[0],code)
            self.assertEqual(calls,[PATH])
            self.assertEqual(waits,[])

    def test_exhaustion(self):
        with self.assertRaises(ReadUnavailable):
            self.run_read([(504,b"",{})]*4)
        self.assertEqual(len(self.calls),4)
        self.assertEqual(self.waits,[.5,1,2])

    def test_tls_redirect_and_proxy_denial_fail_closed(self):
        for outcome in (URLError(ssl.SSLCertVerificationError()),(302,b"",{}),(401,b"",{})):
            with self.assertRaises(ReadUnavailable):
                self.run_read([outcome,OK])
            self.assertEqual(len(self.calls),1)

    def test_no_mutation_paths_or_external_urls(self):
        for path in (PATH+"/recover",PATH+"/delete","/v1/actions","https://other"+PATH,"//other"+PATH,PATH+"?x=1"):
            with self.assertRaises(ValueError):
                self.run_read([OK],path)
            self.assertEqual(self.calls,[])

    def test_media_original_bytes(self):
        path="/v1/media/20261208-183104610-5034/out-result.png"
        result,calls,_=self.run_read([(502,b"",{}),(200,b"original bytes",HEAD)],path,media=True)
        self.assertEqual(result,(200,b"original bytes"))
        self.assertEqual(calls,[path]*2)

    def test_owner_listing_cursor(self):
        path="/v1/jobs?limit=2&before="+"b"*32
        _,calls,_=self.run_read([OK],path)
        self.assertEqual(calls,[path])

if __name__=="__main__":
    unittest.main()
