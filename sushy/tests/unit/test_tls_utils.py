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

import ssl
import tempfile
from unittest import mock

from sushy.tests.unit import base
from sushy import tls_utils


def _has_flags(tls1_1=True, tls1_2=True, tls1_3=True):
    return {'HAS_TLSv1_1': tls1_1, 'HAS_TLSv1_2': tls1_2,
            'HAS_TLSv1_3': tls1_3}


class CheckTLSVersionSupportedTestCase(base.TestCase):

    def setUp(self):
        super().setUp()
        self.ctx = ssl.create_default_context()

    def test_supported_versions(self):
        with mock.patch.multiple(ssl, **_has_flags()):
            for version in ('1.1', '1.2', '1.3'):
                tls_utils.check_tls_version_supported(version, self.ctx)

    def test_invalid_version(self):
        self.assertRaisesRegex(
            ValueError, "tls_min_version must be '1.1', '1.2', or '1.3'",
            tls_utils.check_tls_version_supported, '1.0', self.ctx)

    def test_newer_version_satisfies_minimum(self):
        # A minimum of TLS 1.2 only needs TLS 1.2 *or newer*, so a build
        # that reports TLS 1.2 as unavailable but has TLS 1.3 is fine.
        with mock.patch.multiple(
                ssl, **_has_flags(tls1_1=False, tls1_2=False)):
            tls_utils.check_tls_version_supported('1.2', self.ctx)

    def test_no_version_at_or_above_minimum(self):
        with mock.patch.multiple(
                ssl, **_has_flags(tls1_2=False, tls1_3=False)):
            self.assertRaisesRegex(
                RuntimeError, 'Neither TLS 1.2 nor any newer version',
                tls_utils.check_tls_version_supported, '1.2', self.ctx)

    def test_exceeds_crypto_policy_maximum(self):
        ctx = mock.Mock(spec=ssl.SSLContext,
                        maximum_version=ssl.TLSVersion.TLSv1_2)
        with mock.patch.multiple(ssl, **_has_flags()):
            self.assertRaisesRegex(
                RuntimeError, 'exceeds the maximum TLS version',
                tls_utils.check_tls_version_supported, '1.3', ctx)
            # Versions within the policy are still accepted.
            tls_utils.check_tls_version_supported('1.2', ctx)


class BuildSSLContextTestCase(base.TestCase):

    def test_default_verifies_with_system_cas(self):
        with mock.patch.object(ssl, 'create_default_context',
                               autospec=True,
                               side_effect=ssl.create_default_context) as cdc:
            ctx = tls_utils.build_ssl_context()
        cdc.assert_called_once_with()
        self.assertEqual(ssl.CERT_REQUIRED, ctx.verify_mode)
        self.assertTrue(ctx.check_hostname)

    def test_verify_false(self):
        ctx = tls_utils.build_ssl_context(verify=False)
        self.assertEqual(ssl.CERT_NONE, ctx.verify_mode)
        self.assertFalse(ctx.check_hostname)

    @mock.patch.object(ssl, 'create_default_context', autospec=True)
    def test_verify_ca_bundle_file(self, mock_cdc):
        with tempfile.NamedTemporaryFile() as ca_file:
            ctx = tls_utils.build_ssl_context(verify=ca_file.name)
        mock_cdc.assert_called_once_with(cafile=ca_file.name)
        self.assertIs(mock_cdc.return_value, ctx)

    @mock.patch.object(ssl, 'create_default_context', autospec=True)
    def test_verify_ca_directory(self, mock_cdc):
        with tempfile.TemporaryDirectory() as ca_dir:
            ctx = tls_utils.build_ssl_context(verify=ca_dir)
        mock_cdc.assert_called_once_with(capath=ca_dir)
        self.assertIs(mock_cdc.return_value, ctx)

    def test_verify_missing_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = f'{tmp}/missing-ca.pem'
            exc = self.assertRaises(FileNotFoundError,
                                    tls_utils.build_ssl_context,
                                    verify=missing)
        self.assertEqual(missing, exc.filename)
        self.assertIn(missing, str(exc))

    def test_verify_empty_path_is_missing_not_false(self):
        # An unset CA path must not silently disable verification.
        exc = self.assertRaises(FileNotFoundError,
                                tls_utils.build_ssl_context, verify='')
        self.assertEqual('', exc.filename)

    def test_verify_none_still_verifies(self):
        # Only False disables verification.
        ctx = tls_utils.build_ssl_context(verify=None)
        self.assertEqual(ssl.CERT_REQUIRED, ctx.verify_mode)
        self.assertTrue(ctx.check_hostname)

    def test_tls_min_version(self):
        for version, expected in tls_utils.TLS_VERSION_MAP.items():
            with mock.patch.object(tls_utils, 'check_tls_version_supported',
                                   autospec=True) as mock_check:
                ctx = tls_utils.build_ssl_context(tls_min_version=version)
            mock_check.assert_called_once_with(version, ctx)
            self.assertEqual(expected, ctx.minimum_version)

    def test_tls_min_version_invalid(self):
        self.assertRaisesRegex(
            ValueError, "tls_min_version must be '1.1', '1.2', or '1.3'",
            tls_utils.build_ssl_context, tls_min_version='1.0')

    def test_tls_ciphers(self):
        ctx = tls_utils.build_ssl_context(
            tls_ciphers='ECDHE-RSA-AES256-GCM-SHA384')
        names = [c['name'] for c in ctx.get_ciphers()]
        self.assertIn('ECDHE-RSA-AES256-GCM-SHA384', names)

    def test_tls_ciphers_invalid(self):
        self.assertRaisesRegex(
            ValueError, 'Invalid cipher specification',
            tls_utils.build_ssl_context, tls_ciphers='INVALID_CIPHER')
