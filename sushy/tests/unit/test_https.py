#    Licensed under the Apache License, Version 2.0 (the "License"); you may
#    not use this file except in compliance with the License. You may obtain
#    a copy of the License at
#
#         http://www.apache.org/licenses/LICENSE-2.0
#
#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
#    WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
#    License for the specific language governing permissions and limitations
#    under the License.

"""Tests against a fake Redfish service over real HTTPS on localhost.

These exercise the HTTP library, TLS and the request flow end to end, using
only sushy's public API, so they hold whichever HTTP library sushy uses.
"""

import datetime
import http.server
import ipaddress
import json
import os
import ssl
import tempfile
import threading
import time
from typing import Any
import unittest
from unittest import mock

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization
from cryptography import x509

import sushy
from sushy import auth
from sushy import connector
from sushy import exceptions
from sushy.tests.unit import base

_HERE = os.path.dirname(__file__)
# A self-signed certificate and key for localhost and 127.0.0.1, generated
# by setUpModule().
CERT = ''
KEY = ''

SESSIONS = '/redfish/v1/SessionService/Sessions'
SYSTEM = '/redfish/v1/Systems/1'
RESET = SYSTEM + '/Actions/ComputerSystem.Reset'
TASK_MONITOR = '/redfish/v1/TaskMonitors/1'


def setUpModule() -> None:
    global CERT, KEY
    tmpdir = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(tmpdir.cleanup)
    CERT = os.path.join(tmpdir.name, 'localhost-cert.pem')
    KEY = os.path.join(tmpdir.name, 'localhost-key.pem')
    _generate_certificate(CERT, KEY)


def _generate_certificate(cert_path: str, key_path: str) -> None:
    """Write a self-signed certificate and key for localhost."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,
                                         'localhost')])
    now = datetime.datetime.now(tz=datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName('localhost'),
            x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),
            critical=False)
        # Trusted as its own CA through verify=CERT.
        .add_extension(x509.BasicConstraints(ca=True, path_length=None),
                       critical=True)
        .add_extension(x509.KeyUsage(
            digital_signature=True, key_cert_sign=True,
            content_commitment=False, key_encipherment=False,
            data_encipherment=False, key_agreement=False, crl_sign=False,
            encipher_only=False, decipher_only=False), critical=True)
        .add_extension(x509.ExtendedKeyUsage(
            [x509.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(
            key.public_key()), critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(
                key.public_key()), critical=False)
        .sign(key, hashes.SHA256())
    )
    with open(key_path, 'wb') as f:
        f.write(key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption()))
    with open(cert_path, 'wb') as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))


def _sample(name: str) -> Any:
    with open(os.path.join(_HERE, 'json_samples', name)) as f:
        return json.load(f)


class FakeBMC(http.server.ThreadingHTTPServer):
    """A minimal Redfish service with session authentication and a task."""

    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(('127.0.0.1', 0), _Handler)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(CERT, KEY)
        self.socket = ctx.wrap_socket(self.socket, server_side=True)
        self.url = f'https://localhost:{self.server_address[1]}'
        # (method, path, X-Auth-Token) of every request received.
        self.requests: list[tuple[str, str, str | None]] = []
        self.tokens: set[str] = set()
        self.sessions_created = 0
        # How many more times the task monitor reports the task as running.
        self.task_polls = 0
        # The Retry-After header sent while the task is running, if any.
        self.retry_after: str | None = None
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def stop(self) -> None:
        self.shutdown()
        self.server_close()


class _Handler(http.server.BaseHTTPRequestHandler):

    server: FakeBMC

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _reply(self, status: int, body: Any = None,
               headers: dict[str, str] | None = None) -> None:
        data = b'' if body is None else json.dumps(body).encode()
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        if data:
            self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _handle(self) -> None:
        bmc = self.server
        self.rfile.read(int(self.headers.get('Content-Length', 0)))
        token = self.headers.get('X-Auth-Token')
        bmc.requests.append((self.command, self.path, token))

        if self.path.rstrip('/') == '/redfish/v1':
            return self._reply(200, _sample('root.json'))
        if (self.command, self.path) == ('POST', SESSIONS):
            bmc.sessions_created += 1
            token = f'token-{bmc.sessions_created}'
            bmc.tokens.add(token)
            return self._reply(201, {}, {
                'X-Auth-Token': token,
                'Location': f'{SESSIONS}/{bmc.sessions_created}'})
        if token not in bmc.tokens:
            return self._reply(401, {'error': {'message': 'No session'}})
        if self.command == 'DELETE' and self.path.startswith(SESSIONS):
            bmc.tokens.discard(token)
            return self._reply(204)
        if (self.command, self.path) == ('GET', SYSTEM):
            return self._reply(200, _sample('system.json'))
        if (self.command, self.path) == ('POST', RESET):
            return self._reply(202, headers={'Location': TASK_MONITOR})
        if (self.command, self.path) == ('GET', TASK_MONITOR):
            if bmc.task_polls:
                bmc.task_polls -= 1
                return self._reply(202, headers=(
                    {'Retry-After': bmc.retry_after} if bmc.retry_after
                    else None))
            return self._reply(200, {'TaskState': 'Completed'})
        self._reply(404, {'error': {'message': 'Not found'}})

    do_GET = do_POST = do_PATCH = do_DELETE = _handle


class HTTPSTestCase(base.TestCase):

    def setUp(self):
        super().setUp()
        self.bmc = FakeBMC()
        self.addCleanup(self.bmc.stop)

    def _connector(self, **kwargs: Any) -> connector.Connector:
        conn = connector.Connector(self.bmc.url, **kwargs)
        self.addCleanup(conn.close)
        return conn

    @mock.patch.object(time, 'sleep', autospec=True)
    def test_certificate_verification(self, mock_sleep):
        for kwargs in ({'verify': CERT},
                       {'verify': CERT, 'tls_min_version': '1.3'},
                       {'verify': False}):
            with self.subTest(**kwargs):
                response = self._connector(**kwargs).get('/redfish/v1')
                self.assertEqual(200, response.status_code)

        # Not signed by a trusted CA: fails without retrying, and before
        # any request reaches the BMC.
        self.bmc.requests.clear()
        self.assertRaisesRegex(exceptions.ConnectionError,
                               'CERTIFICATE_VERIFY_FAILED',
                               self._connector(verify=True).get,
                               '/redfish/v1')
        mock_sleep.assert_not_called()
        self.assertEqual([], self.bmc.requests)

    def test_session_flow(self):
        session_auth = auth.SessionAuth('admin', 'secret')
        root = sushy.Sushy(self.bmc.url, auth=session_auth, verify=CERT)
        system = root.get_system(SYSTEM)
        self.assertEqual('437XR1138R2', system.identity)

        # The BMC drops the session: sushy logs in again and retries.
        self.bmc.tokens.clear()
        system.refresh()
        session_auth.close()

        self.assertEqual([
            ('GET', '/redfish/v1/', None),
            ('POST', SESSIONS, None),
            ('GET', SYSTEM, 'token-1'),
            ('GET', SYSTEM, 'token-1'),
            ('POST', SESSIONS, None),
            ('GET', SYSTEM, 'token-2'),
            ('DELETE', SESSIONS + '/2', 'token-2'),
        ], self.bmc.requests)
        self.assertEqual(set(), self.bmc.tokens)

    @mock.patch.object(time, 'sleep', autospec=True)
    def test_blocking_task_monitor(self, mock_sleep):
        self.bmc.tokens.add('token')
        # A connect timeout makes the request timeout a (connect, read)
        # pair, which the task monitor must accept.
        conn = self._connector(verify=CERT, connect_timeout=5)
        conn.set_http_session_auth('token')

        # Polled every second by default, or as often as Retry-After says.
        for retry_after, sleep_for in ((None, 1), ('2', 2)):
            with self.subTest(retry_after=retry_after):
                self.bmc.requests.clear()
                mock_sleep.reset_mock()
                self.bmc.task_polls = 2
                self.bmc.retry_after = retry_after

                response = conn.post(RESET, data={'ResetType': 'On'},
                                     blocking=True, timeout=30)

                self.assertEqual(200, response.status_code)
                self.assertEqual({'TaskState': 'Completed'}, response.json())
                self.assertEqual(
                    ['POST', 'GET', 'GET', 'GET'],
                    [method for method, _, _ in self.bmc.requests])
                self.assertEqual([mock.call(sleep_for)] * 2,
                                 mock_sleep.call_args_list)
