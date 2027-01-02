"""Legacy TLS handshake support, checked without touching a real device."""

import ssl
import unittest
from unittest.mock import patch

import requests

from venstarcolortouch import VenstarColorTouch
from venstarcolortouch.venstarcolortouch import LegacyTLSAdapter

LEGACY_SERVER_CONNECT = getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)


class LegacyTLSAdapterTests(unittest.TestCase):
    def pool_context(self, verify):
        adapter = LegacyTLSAdapter(verify=verify)
        self.addCleanup(adapter.close)
        return adapter.poolmanager.connection_pool_kw["ssl_context"]

    def test_context_allows_legacy_server_connect(self):
        context = self.pool_context(verify=False)
        self.assertTrue(context.options & LEGACY_SERVER_CONNECT)

    def test_context_accepts_sha1_key_exchange_signatures(self):
        context = self.pool_context(verify=False)
        self.assertEqual(context.security_level, 0)

    def test_unverified_context_matches_verify_false(self):
        context = self.pool_context(verify=False)
        self.assertEqual(context.verify_mode, ssl.CERT_NONE)
        self.assertFalse(context.check_hostname)

    def test_verified_context_still_checks_certificates(self):
        context = self.pool_context(verify=True)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.options & LEGACY_SERVER_CONNECT)


class RequestRoutingTests(unittest.TestCase):
    def sent_through(self, proto):
        """Return the adapter a request for this protocol is sent through."""
        used = []

        def fake_send(adapter, request, **kwargs):
            used.append(adapter)
            response = requests.Response()
            response.status_code = 200
            response._content = b'{"api_ver": 5, "type": "residential"}'
            return response

        client = VenstarColorTouch("thermostat.invalid", timeout=1, proto=proto)
        with patch.object(requests.adapters.HTTPAdapter, "send", fake_send):
            self.assertTrue(client.login())
        return used[0]

    def test_https_requests_use_the_legacy_adapter(self):
        self.assertIsInstance(self.sent_through("https"), LegacyTLSAdapter)

    def test_http_requests_are_unchanged(self):
        self.assertNotIsInstance(self.sent_through("http"), LegacyTLSAdapter)

    def test_http_requests_never_build_the_legacy_adapter(self):
        # A TLS library that rejects the legacy settings must not break HTTP.
        target = "venstarcolortouch.venstarcolortouch.LegacyTLSAdapter"
        with patch(target, side_effect=AssertionError("adapter was built")):
            self.sent_through("http")


if __name__ == "__main__":
    unittest.main()
