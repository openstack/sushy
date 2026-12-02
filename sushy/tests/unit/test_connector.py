# Copyright 2017 Red Hat, Inc.
# All Rights Reserved.
#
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

from http import client as http_client
import json
import time
from unittest import mock

import requests

from sushy import auth as sushy_auth
from sushy import connector
from sushy import exceptions
from sushy.tests.unit import base


class ConnectorMethodsTestCase(base.TestCase):

    @mock.patch.object(sushy_auth, 'SessionOrBasicAuth', autospec=True)
    def setUp(self, mock_auth):
        mock_auth.get_session_key.return_value = None
        super().setUp()
        self.conn = connector.Connector(
            'http://foo.bar:1234', verify=True)
        self.conn._auth = mock_auth
        self.data = {'fake': 'data'}
        self.headers = {'X-Fake': 'header'}

    def test_init_with_credentials(self):
        conn = connector.Connector('http://foo.bar:1234',
                                   username='admin',
                                   password='password')
        self.assertEqual(conn._basic_auth, ('admin', 'password'))
        self.assertTrue(conn.uses_basic_auth)

    def test_init_with_callback(self):
        def response_callback(response):
            return

        conn = connector.Connector('http://foo.bar:1234',
                                   username='admin',
                                   password='password',
                                   response_callback=response_callback)
        self.assertIs(conn._response_callback, response_callback)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_get(self, mock__op):
        self.conn.get(path='fake/path', data=self.data.copy(),
                      headers=self.headers.copy())
        mock__op.assert_called_once_with(mock.ANY, 'GET', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=False, timeout=None)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_get_blocking(self, mock__op):
        self.conn.get(path='fake/path', data=self.data.copy(),
                      headers=self.headers.copy(), blocking=True)
        mock__op.assert_called_once_with(mock.ANY, 'GET', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=True, timeout=None)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_post(self, mock__op):
        self.conn.post(path='fake/path', data=self.data.copy(),
                       headers=self.headers.copy())
        mock__op.assert_called_once_with(mock.ANY, 'POST', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=False, timeout=None)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_post_blocking(self, mock__op):
        self.conn.post(path='fake/path', data=self.data.copy(),
                       headers=self.headers.copy(), blocking=True, timeout=120)
        mock__op.assert_called_once_with(mock.ANY, 'POST', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=True, timeout=120)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_patch(self, mock__op):
        self.conn.patch(path='fake/path', data=self.data.copy(),
                        headers=self.headers.copy())
        mock__op.assert_called_once_with(mock.ANY, 'PATCH', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=False, timeout=None)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_patch_blocking(self, mock__op):
        self.conn.patch(path='fake/path', data=self.data.copy(), timeout=120,
                        headers=self.headers.copy(), blocking=True)
        mock__op.assert_called_once_with(mock.ANY, 'PATCH', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=True, timeout=120)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_put(self, mock__op):
        self.conn.put(path='fake/path', data=self.data.copy(),
                      headers=self.headers.copy())
        mock__op.assert_called_once_with(mock.ANY, 'PUT', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=False, timeout=None)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_put_blocking(self, mock__op):
        self.conn.put(path='fake/path', data=self.data.copy(), timeout=120,
                      headers=self.headers.copy(), blocking=True)
        mock__op.assert_called_once_with(mock.ANY, 'PUT', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=True, timeout=120)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_delete(self, mock__op):
        self.conn.delete(path='fake/path', data=self.data.copy(),
                         headers=self.headers.copy())
        mock__op.assert_called_once_with(mock.ANY, 'DELETE', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=False, timeout=None)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_delete_blocking(self, mock__op):
        self.conn.delete(path='fake/path', data=self.data.copy(), timeout=120,
                         headers=self.headers.copy(), blocking=True)
        mock__op.assert_called_once_with(mock.ANY, 'DELETE', 'fake/path',
                                         data=self.data, headers=self.headers,
                                         blocking=True, timeout=120)

    def test_set_auth(self):
        mock_auth = mock.MagicMock()
        self.conn.set_auth(mock_auth)
        self.assertEqual(mock_auth, self.conn._auth)

    def test_set_http_basic_auth(self):
        self.conn.set_http_basic_auth('foo', 'secret')
        self.assertEqual(('foo', 'secret'), self.conn._basic_auth)
        self.assertTrue(self.conn.uses_basic_auth)
        # Credentials must not leak into the HTTP library's session.
        self.assertIsNone(self.conn._session.auth)

    def test_set_http_session_auth(self):
        self.conn.set_http_session_auth('hash-token')
        self.assertEqual('hash-token', self.conn._auth_token)
        self.assertFalse(self.conn.uses_basic_auth)
        # Credentials must not leak into the HTTP library's session.
        self.assertNotIn('X-Auth-Token', self.conn._session.headers)

    def test_set_http_session_auth_replaces_basic_auth(self):
        self.conn.set_http_basic_auth('foo', 'secret')
        self.conn.set_http_session_auth('hash-token')
        self.assertIsNone(self.conn._basic_auth)
        self.assertEqual('hash-token', self.conn._auth_token)

    def test_clear_auth(self):
        self.conn.set_http_basic_auth('foo', 'secret')
        self.conn._auth_token = 'hash-token'
        self.conn.clear_auth()
        self.assertIsNone(self.conn._basic_auth)
        self.assertIsNone(self.conn._auth_token)
        self.assertFalse(self.conn.uses_basic_auth)

    def test_close(self):
        session = mock.Mock(spec=requests.Session)
        self.conn._session = session
        self.conn.close()
        session.close.assert_called_once_with()


class ConnectorOpTestCase(base.TestCase):

    @mock.patch.object(sushy_auth, 'SessionOrBasicAuth', autospec=True)
    def setUp(self, mock_auth):
        mock_auth.get_session_key.return_value = None
        mock_auth._session_key = None
        self.auth = mock_auth
        super().setUp()
        self.conn = connector.Connector(
            'http://foo.bar:1234', verify=True,
            server_side_retries=10, server_side_retries_delay=3)
        self.conn._auth = mock_auth
        self.data = {'fake': 'data'}
        self.headers = {'Accept-Encoding': 'identity', 'OData-Version': '4.0'}
        self.session = mock.Mock(spec=requests.Session)
        self.conn._session = self.session
        self.request = self.session.request
        self.request.return_value.status_code = http_client.OK

    def test_ok_get(self):
        self.conn._op('GET', path='fake/path')
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234/fake/path',
            headers=self.headers, json=None, verify=True, timeout=60)

    def test_ok_get_with_headers(self):
        self.conn._op('GET', path='fake/path', headers={'answer': '42'})
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234/fake/path',
            headers=dict(self.headers, answer='42'),
            json=None, verify=True, timeout=60)

    def test_ok_get_default_timeout(self):
        self.conn._default_request_timeout = 42
        self.conn._op('GET', path='fake/path')
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234/fake/path',
            headers=self.headers, json=None, verify=True, timeout=42)

    def test_ok_get_connect_timeout_tuple(self):
        self.conn._default_request_timeout = 60
        self.conn._connect_timeout = 10
        self.conn._op('GET', path='fake/path')
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234/fake/path',
            headers=self.headers, json=None, verify=True, timeout=(10, 60))

    def test_connect_timeout_not_double_wrapped_on_retry(self):
        """Test that timeout tuple is not double-wrapped on recursive retry.

        When connect_timeout is set, _op() wraps timeout into a
        (connect, read) tuple. On retry _op() calls itself recursively,
        passing the already-wrapped tuple. Without the isinstance guard
        this results in (connect, (connect, read)) which requests rejects.
        Regression test for https://bugs.launchpad.net/sushy/+bug/2146416
        """
        self.conn._connect_timeout = 10
        self.conn._default_request_timeout = 60
        self.request.side_effect = [
            mock.Mock(status_code=http_client.NOT_ACCEPTABLE),
            mock.Mock(status_code=http_client.OK),
        ]
        self.conn._op('GET', 'http://foo.bar')

        self.assertEqual(2, self.request.call_count)
        headers_no_accept = self.headers.copy()
        headers_no_accept.pop('Accept-Encoding')
        # Both the original and the retried request must use the same
        # (connect, read) timeout tuple - never a nested tuple.
        self.request.assert_has_calls([
            mock.call('GET', 'http://foo.bar', headers=self.headers,
                      json=None, verify=True, timeout=(10, 60)),
            mock.call('GET', 'http://foo.bar',
                      headers=headers_no_accept,
                      json=None, verify=True, timeout=(10, 60)),
        ])

    def test_response_callback(self):
        mock_response_callback = mock.MagicMock()
        self.conn._response_callback = mock_response_callback

        self.conn._op('GET', path='fake/path', headers=self.headers)
        self.assertEqual(1, mock_response_callback.call_count)

    def test_ok_get_url_redirect_false(self):
        self.conn._op('GET', path='fake/path', allow_redirects=False)
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234/fake/path',
            headers=self.headers, json=None, allow_redirects=False,
            verify=True, timeout=60)

    def test_ok_post(self):
        self.conn._op('POST', path='fake/path', data=self.data.copy())
        self.request.assert_called_once_with(
            'POST', 'http://foo.bar:1234/fake/path',
            json=self.data,
            headers=dict(self.headers, **{'Content-Type': 'application/json'}),
            verify=True, timeout=60)

    def test_ok_post_with_headers(self):
        self.conn._op('POST', path='fake/path', data=self.data.copy(),
                      headers={'answer': 42})
        self.request.assert_called_once_with(
            'POST', 'http://foo.bar:1234/fake/path',
            json=self.data,
            headers=dict(self.headers, **{'Content-Type': 'application/json',
                                          'answer': 42}),
            verify=True, timeout=60)

    def test_ok_put(self):
        self.conn._op('PUT', path='fake/path', data=self.data.copy())
        self.request.assert_called_once_with(
            'PUT', 'http://foo.bar:1234/fake/path',
            headers=dict(self.headers, **{'Content-Type': 'application/json'}),
            json=self.data, verify=True, timeout=60)

    def test_ok_delete(self):
        self.conn._op('DELETE', path='fake/path')
        self.request.assert_called_once_with(
            'DELETE', 'http://foo.bar:1234/fake/path',
            headers=self.headers, json=None, verify=True, timeout=60)

    def test_ok_post_with_session(self):
        self.conn.set_http_session_auth('asdf1234')
        expected_headers = self.headers.copy()
        expected_headers['OData-Version'] = '4.0'
        expected_headers['Content-Type'] = 'application/json'
        expected_headers['X-Auth-Token'] = 'asdf1234'
        headers = self.headers.copy()
        self.conn._op('POST', path='fake/path', headers=headers,
                      data=self.data)
        self.request.assert_called_once_with(
            'POST', 'http://foo.bar:1234/fake/path',
            json=self.data, headers=expected_headers, verify=True, timeout=60)
        # The caller's headers must not be modified.
        self.assertEqual(self.headers, headers)

    def test_ok_get_with_session_explicit_token_header(self):
        self.conn.set_http_session_auth('asdf1234')
        self.conn._op('GET', path='fake/path',
                      headers={'x-auth-token': 'override'})
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234/fake/path',
            headers=dict(self.headers, **{'x-auth-token': 'override'}),
            json=None, verify=True, timeout=60)

    def test_ok_get_with_basic_auth(self):
        self.conn.set_http_basic_auth('foo', 'secret')
        self.conn._op('GET', path='fake/path')
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234/fake/path',
            headers=self.headers, json=None, verify=True, timeout=60,
            auth=('foo', 'secret'))

    def test_ok_get_with_basic_auth_explicit_auth_kwarg(self):
        self.conn.set_http_basic_auth('foo', 'secret')
        self.conn._op('GET', path='fake/path', auth=('bar', 'other'))
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234/fake/path',
            headers=self.headers, json=None, verify=True, timeout=60,
            auth=('bar', 'other'))

    def test_ok_get_with_session_token_header_removed(self):
        self.conn.set_http_session_auth('asdf1234')
        self.conn._op('GET', path='fake/path',
                      headers={'X-Auth-Token': None})
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234/fake/path',
            headers=self.headers, json=None, verify=True, timeout=60)

    def test_session_reauth_retry_uses_new_token(self):
        self.conn.set_http_session_auth('old-token')
        self.auth.can_refresh_session.return_value = True

        def _refresh():
            self.conn.set_http_session_auth('new-token')

        self.auth.refresh_session.side_effect = _refresh
        first_response = mock.MagicMock()
        first_response.status_code = http_client.UNAUTHORIZED
        first_response.json.side_effect = ValueError('no json')
        second_response = mock.MagicMock()
        second_response.status_code = http_client.OK
        self.request.side_effect = [first_response, second_response]

        self.conn._op('GET', path='fake/path')

        self.request.assert_has_calls([
            mock.call('GET', 'http://foo.bar:1234/fake/path',
                      headers=dict(self.headers,
                                   **{'X-Auth-Token': 'old-token'}),
                      json=None, verify=True, timeout=60),
            mock.call('GET', 'http://foo.bar:1234/fake/path',
                      headers=dict(self.headers,
                                   **{'X-Auth-Token': 'new-token'}),
                      json=None, verify=True, timeout=60),
        ])

    def test_odata_version_header_redfish(self):
        path = '/redfish/v1/path'
        headers = dict(self.headers)
        expected_headers = dict(self.headers)
        expected_headers['OData-Version'] = '4.0'
        self.request.reset_mock()
        self.conn._op('GET', path=path, headers=headers)
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234' + path,
            headers=expected_headers, json=None, verify=True, timeout=60)

    def test_odata_version_header_redfish_existing_header(self):
        path = '/redfish/v1/foo'
        headers = {'OData-Version': '3.0'}
        expected_headers = dict(self.headers, **headers)
        self.conn._op('GET', path=path, headers=headers)
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234' + path,
            headers=expected_headers, json=None, verify=True, timeout=60)

    def test_remove_header_accept_encoding(self):
        path = '/redfish/v1/foo'
        headers = {'Accept-Encoding': None}
        self.headers.pop('Accept-Encoding')
        self.conn._op('GET', path=path, headers=headers)
        self.request.assert_called_once_with(
            'GET', 'http://foo.bar:1234' + path,
            headers=self.headers, json=None, verify=True, timeout=60)

    def test_timed_out_session_unable_to_create_session(self):
        self.conn._auth.can_refresh_session.return_value = False
        self.conn._session = self.session
        self.request = self.session.request
        self.request.return_value.status_code = http_client.FORBIDDEN
        self.request.return_value.json.side_effect = ValueError('no json')
        mock_response = mock.Mock()
        mock_response.json.side_effect = ValueError('no json')
        mock_response.status_code = http_client.FORBIDDEN
        self.conn._auth.authenticate.side_effect = \
            exceptions.AccessError('POST', 'fake/path', mock_response)
        with self.assertRaisesRegex(exceptions.AccessError,
                                    'unknown error') as ae:
            self.conn._op('POST', path='fake/path', data=self.data,
                          headers=self.headers)
        exc = ae.exception
        self.assertEqual(http_client.FORBIDDEN, exc.status_code)

    def test_timed_out_session_re_established(self):
        self.auth._session_key = 'asdf1234'
        self.auth.get_session_key.return_value = 'asdf1234'
        self.conn._auth = self.auth
        self.session = mock.Mock(spec=requests.Session)
        self.conn._session = self.session
        self.request = self.session.request
        first_response = mock.MagicMock()
        first_response.status_code = http_client.FORBIDDEN
        second_response = mock.MagicMock()
        second_response.status_code = http_client.OK
        second_response.json = {'Test': 'Testing'}
        self.request.side_effect = [first_response, second_response]
        response = self.conn._op('POST', path='fake/path', data=self.data,
                                 headers=self.headers)
        self.auth.refresh_session.assert_called_with()
        self.auth.can_refresh_session.assert_called_with()
        self.assertEqual(response.json, second_response.json)

    def test_timed_out_session_timed_out_refresh(self):
        self.auth._session_key = 'asdf1234'
        self.auth.get_session_key.return_value = 'asdf1234'
        self.conn._auth = self.auth
        self.session = mock.Mock(spec=requests.Session)
        self.conn._session = self.session
        self.request = self.session.request
        first_response = mock.MagicMock()
        first_response.status_code = http_client.FORBIDDEN
        second_response = first_response
        self.auth.refresh_session.side_effect = \
            exceptions.ConnectionError('meow')
        third_response = mock.MagicMock()
        third_response.status_code = http_client.OK
        third_response.json = {'Test': 'Testing'}
        self.auth.can_refresh_session.return_value = True

        self.request.side_effect = [first_response, second_response,
                                    third_response]
        self.assertRaises(exceptions.ConnectionError, self.conn._op, 'POST',
                          path='fake/path', data=self.data,
                          headers=self.headers)
        self.auth.refresh_session.assert_called_with()
        self.auth.refresh_session.reset_mock()
        # Normally, this would be reset by refresh_session, but given
        # the heavy mocking, we need to do it for this test.
        self.auth._session_key = None
        self.auth.get_session_key.return_value = None
        self.auth.can_refresh_session.return_value = False

        response = self.conn._op('POST', path='fake/path', data=self.data,
                                 headers=self.headers)
        self.auth.refresh_session.assert_not_called()
        self.auth.authenticate.assert_called_once()
        self.assertEqual(response.json, third_response.json)

    def test_timed_out_session_fail_after_reestablish(self):
        self.auth._session_key = 'asdf1234'
        self.auth.get_session_key.return_value = 'asdf1234'
        self.conn._auth = self.auth
        self.session = mock.Mock(spec=requests.Session)
        self.conn._session = self.session
        self.request = self.session.request
        first_response = mock.MagicMock()
        first_response.status_code = http_client.FORBIDDEN
        second_response = mock.MagicMock()
        second_response.status_code = http_client.BAD_REQUEST
        self.request.side_effect = [first_response, second_response]
        self.assertRaises(exceptions.BadRequestError,
                          self.conn._op,
                          'POST', path='fake/path', data=self.data,
                          headers=self.headers)
        self.auth.refresh_session.assert_called_with()
        self.auth.can_refresh_session.assert_called_with()

    def test_timed_out_session_fail_after_reestablish_no_recursion(self):
        self.auth._session_key = 'asdf1234'
        self.auth.get_session_key.return_value = 'asdf1234'
        self.conn._auth = self.auth
        self.session = mock.Mock(spec=requests.Session)
        self.conn._session = self.session
        self.request = self.session.request
        first_response = mock.MagicMock()
        first_response.status_code = http_client.FORBIDDEN
        second_response = mock.MagicMock()
        second_response.status_code = http_client.FORBIDDEN
        self.request.side_effect = [first_response, second_response]
        self.assertRaises(exceptions.AccessError,
                          self.conn._op,
                          'POST', path='fake/path', data=self.data,
                          headers=self.headers)
        self.auth.refresh_session.assert_called_with()
        self.auth.can_refresh_session.assert_called_with()

    @mock.patch.object(time, 'sleep', autospec=True)
    def test_connection_error(self, mock_sleep):
        self.request.side_effect = requests.exceptions.ConnectionError
        self.assertRaises(exceptions.ConnectionError, self.conn._op, 'GET')

    def test_unknown_http_error(self):
        self.request.return_value.status_code = http_client.CONFLICT
        self.request.return_value.json.side_effect = ValueError('no json')

        with self.assertRaisesRegex(exceptions.HTTPError,
                                    'unknown error') as cm:
            self.conn._op('GET', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.CONFLICT, exc.status_code)
        self.assertIsNone(exc.body)
        self.assertIsNone(exc.detail)

    def test_known_http_error(self):
        self.request.return_value.status_code = http_client.BAD_REQUEST
        with open('sushy/tests/unit/json_samples/error.json') as f:
            self.request.return_value.json.return_value = json.load(f)

        with self.assertRaisesRegex(exceptions.BadRequestError,
                                    'body submitted was malformed JSON') as cm:
            self.conn._op('GET', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.BAD_REQUEST, exc.status_code)
        self.assertIsNotNone(exc.body)
        self.assertIn('body submitted was malformed JSON', exc.detail)
        self.assertEqual(len(exc.extended_info), 3, exc.extended_info)

    def test_known_http_error_nonlist_ext_info(self):
        self.request.return_value.status_code =\
            http_client.UNSUPPORTED_MEDIA_TYPE
        with open('sushy/tests/unit/json_samples/'
                  'error_single_ext_info.json') as f:
            self.request.return_value.json.return_value = json.load(f)

        with self.assertRaisesRegex(exceptions.HTTPError,
                                    'See Resolution for information') as cm:
            self.conn._op('POST', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.UNSUPPORTED_MEDIA_TYPE, exc.status_code)
        self.assertIsNotNone(exc.body)
        self.assertIn('See Resolution for information', exc.detail)
        self.assertIn('unsupported media type',
                      exc.extended_info['Resolution'])

    def test_known_http_error_string_body(self):
        self.request.return_value.status_code = http_client.BAD_REQUEST
        self.request.return_value.json.return_value = 'EOF'

        with self.assertRaisesRegex(exceptions.BadRequestError,
                                    'unknown error') as cm:
            self.conn._op('POST', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.BAD_REQUEST, exc.status_code)
        self.assertIsNone(exc.body)
        self.assertIsNone(exc.detail)

    def test_known_http_error_null_body(self):
        self.request.return_value.status_code = http_client.BAD_REQUEST
        self.request.return_value.json.return_value = None

        with self.assertRaisesRegex(exceptions.BadRequestError,
                                    'unknown error') as cm:
            self.conn._op('POST', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.BAD_REQUEST, exc.status_code)
        self.assertIsNone(exc.body)
        self.assertIsNone(exc.detail)

    @mock.patch('time.sleep', autospec=True)
    def test_not_found_error(self, mock_sleep):
        self.request.return_value.status_code = http_client.NOT_FOUND
        self.request.return_value.json.side_effect = ValueError('no json')

        with self.assertRaisesRegex(exceptions.ResourceNotFoundError,
                                    'Resource http://foo.bar not found') as cm:
            self.conn._op('GET', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.NOT_FOUND, exc.status_code)
        self.assertFalse(mock_sleep.called)
        self.assertEqual(1, self.request.call_count)

    @mock.patch('time.sleep', autospec=True)
    def test_server_error(self, mock_sleep):
        self.request.return_value.status_code = (
            http_client.INTERNAL_SERVER_ERROR)
        self.request.return_value.json.side_effect = ValueError('no json')

        with self.assertRaisesRegex(exceptions.ServerSideError,
                                    'unknown error') as cm:
            self.conn._op('GET', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.INTERNAL_SERVER_ERROR, exc.status_code)
        self.assertEqual(10, mock_sleep.call_count)
        self.assertEqual(11, self.request.call_count)

    @mock.patch('time.sleep', autospec=True)
    def test_op_retry_on_server_500_sys518(self, mock_sleep):
        response_info = {"error": {"@Message.ExtendedInfo": [
            {'MessageId': 'IDRAC.2.7.SYS518'}]}}
        mock_error = mock.Mock()
        mock_error.status_code = 500
        mock_error.json.return_value = response_info
        self.request.return_value.status_code = (
            http_client.INTERNAL_SERVER_ERROR)
        self.request.return_value.json.side_effect =\
            exceptions.ServerSideError(
                method='DELETE', url='http://foo.bar', response=mock_error)

        self.assertRaises(exceptions.ServerSideError, self.conn._op, 'DELETE',
                          'http://foo.bar')
        self.assertEqual(10, mock_sleep.call_count)
        self.assertEqual(11, self.request.call_count)

    @mock.patch('time.sleep', autospec=True)
    def test_op_retry_on_server_500_other_than_sys518(self, mock_sleep):
        response_info = {"error": {"@Message.ExtendedInfo": [
            {'MessageId': 'IDRAC.2.7.SYS999'}]}}
        mock_error = mock.Mock()
        mock_error.status_code = 500
        mock_error.json.return_value = response_info
        self.request.return_value.status_code = (
            http_client.INTERNAL_SERVER_ERROR)
        self.request.return_value.json.side_effect =\
            exceptions.ServerSideError(
                method='DELETE', url='http://foo.bar', response=mock_error)

        self.assertRaises(exceptions.ServerSideError, self.conn._op, 'DELETE',
                          'http://foo.bar')
        self.assertEqual(0, mock_sleep.call_count)
        self.assertEqual(1, self.request.call_count)

    @mock.patch('time.sleep', autospec=True)
    def test_op_retry_on_server_400_ilo_not_ready(self, mock_sleep):
        response_info = {"error": {"@Message.ExtendedInfo": [
            {'MessageId': 'iLO.2.15.InvalidOperationForSystemState'}]}}
        mock_error = mock.Mock()
        mock_error.status_code = 400
        mock_error.json.return_value = response_info
        self.request.return_value.status_code = (
            http_client.INTERNAL_SERVER_ERROR)
        self.request.return_value.json.side_effect =\
            exceptions.ServerSideError(
                method='DELETE', url='http://foo.bar', response=mock_error)

        self.assertRaises(exceptions.ServerSideError, self.conn._op, 'DELETE',
                          'http://foo.bar')
        self.assertEqual(10, mock_sleep.call_count)
        self.assertEqual(11, self.request.call_count)

    @mock.patch('time.sleep', autospec=True)
    def test_op_retry_on_server_400_ilo_not_ready_other_error(self,
                                                              mock_sleep):
        response_info = {"error": {"@Message.ExtendedInfo": [
            {'MessageId': 'iLO.Invalid'}]}}
        mock_error = mock.Mock()
        mock_error.status_code = 400
        mock_error.json.return_value = response_info
        self.request.return_value.status_code = (
            http_client.INTERNAL_SERVER_ERROR)
        self.request.return_value.json.side_effect =\
            exceptions.ServerSideError(
                method='DELETE', url='http://foo.bar', response=mock_error)

        self.assertRaises(exceptions.ServerSideError, self.conn._op, 'DELETE',
                          'http://foo.bar')
        self.assertEqual(0, mock_sleep.call_count)
        self.assertEqual(1, self.request.call_count)

    def test_op_retry_without_identity(self):
        self.request.side_effect = [
            mock.Mock(status_code=http_client.NOT_ACCEPTABLE),
            mock.Mock(status_code=http_client.OK),
        ]
        self.conn._op('GET', 'http://foo.bar')

        self.assertEqual(2, self.request.call_count)
        headers_no_accept = self.headers.copy()
        headers_no_accept.pop('Accept-Encoding')
        self.request.assert_has_calls([
            mock.call('GET', 'http://foo.bar', headers=self.headers,
                      json=None, verify=True, timeout=60),
            mock.call('GET', 'http://foo.bar', headers=headers_no_accept,
                      json=None, verify=True, timeout=60),
        ])

    def test_op_retry_without_identity_fails(self):
        self.request.return_value.status_code = http_client.NOT_ACCEPTABLE
        self.assertRaises(exceptions.NotAcceptableError, self.conn._op,
                          'GET', 'http://foo.bar')
        self.assertEqual(2, self.request.call_count)

    def test_access_error(self):
        self.conn._auth = None

        self.request.return_value.status_code = http_client.FORBIDDEN
        self.request.return_value.json.side_effect = ValueError('no json')

        with self.assertRaisesRegex(exceptions.AccessError,
                                    'unknown error') as cm:
            self.conn._op('GET', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.FORBIDDEN, exc.status_code)

    def test_access_error_on_session_post_does_not_retry(self):
        self.request.return_value.status_code = http_client.FORBIDDEN
        self.request.return_value.json.side_effect = ValueError('no json')

        self.conn._sessions_uri = '/redfish/v1/SessionService/Sessions'

        with self.assertRaisesRegex(exceptions.AccessError,
                                    'unknown error') as cm:
            self.conn._op('POST', 'http://foo.bar/redfish/v1/Session'
                                  'Service/Sessions',
                          data={'foo': 'bar'})
        exc = cm.exception
        self.assertEqual(http_client.FORBIDDEN, exc.status_code)
        self.request.assert_called_once()

    def test_access_error_triggers_auth_attempt(self):
        self.conn._auth.can_refresh_session.return_value = False
        value_error = ValueError('no json')
        mock_response = mock.Mock()
        mock_response.json.side_effect = value_error
        mock_response.status_code = http_client.FORBIDDEN
        self.conn._session = self.session
        # This doesn't test/wire all way back through auth -> main
        # and ultimately we want to make sure we get an error all
        # the way back.
        self.conn._auth.authenticate.side_effect = \
            exceptions.AccessError('GET', '/', mock_response)
        self.request.return_value.status_code = http_client.FORBIDDEN
        self.request.return_value.json.side_effect = value_error

        with self.assertRaisesRegex(exceptions.AccessError,
                                    'unknown error') as cm:
            self.conn._op('GET', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.FORBIDDEN, exc.status_code)
        self.conn._auth.authenticate.assert_called_once()

    def test_access_error_without_auth(self):
        self.conn._auth = None

        self.request.return_value.status_code = http_client.FORBIDDEN
        self.request.return_value.json.side_effect = ValueError('no json')

        with self.assertRaisesRegex(exceptions.AccessError,
                                    'unknown error') as cm:
            self.conn._op('GET', 'http://foo.bar')
        exc = cm.exception
        self.assertEqual(http_client.FORBIDDEN, exc.status_code)

    @mock.patch.object(connector.LOG, 'debug', autospec=True)
    def test_access_error_service_session_reauth(self, mock_log):
        self.conn._auth.can_refresh_session.return_value = False

        self.request.return_value.status_code = http_client.FORBIDDEN
        mock_response = mock.Mock()
        mock_response.json.side_effect = ValueError('no json')
        mock_response.status_code = http_client.FORBIDDEN
        self.conn._session = self.session
        self.conn._auth.authenticate.side_effect = \
            exceptions.AccessError('POST', 'fake/path', mock_response)
        self.request.return_value.json.side_effect = ValueError('no json')

        with self.assertRaisesRegex(exceptions.AccessError,
                                    'unknown error') as cm:
            self.conn._op('GET', 'http://redfish/v1/SessionService')
        exc = cm.exception
        self.assertEqual(http_client.FORBIDDEN, exc.status_code)
        self.conn._auth.authenticate.assert_called_once()

    @mock.patch.object(connector.LOG, 'debug', autospec=True)
    def test_access_error_service_session_no_auth(self, mock_log):
        self.conn._auth = None

        self.request.return_value.status_code = http_client.FORBIDDEN
        self.request.return_value.json.side_effect = ValueError('no json')

        with self.assertRaisesRegex(exceptions.AccessError,
                                    'unknown error') as cm:
            self.conn._op('GET', 'http://redfish/v1/SessionService')
        exc = cm.exception
        mock_log.assert_called_with(
            'HTTP GET of SessionService failed %s, '
            'this is expected prior to authentication', 'HTTP GET '
            'http://redfish/v1/SessionService returned code '
            f'{http_client.FORBIDDEN!s}. unknown error Extended '
            'information: None')
        self.assertEqual(http_client.FORBIDDEN, exc.status_code)

    def test_blocking_no_location_header(self):
        self.request.return_value.status_code = http_client.ACCEPTED
        self.request.return_value.headers = {'retry-after': '5'}
        with self.assertRaisesRegex(exceptions.ConnectionError,
                                    'status 202, but no Location header'):
            self.conn._op('POST', 'http://foo.bar', blocking=True)

    @mock.patch('sushy.connector.time.sleep', autospec=True)
    def test_blocking_task_fails(self, mock_sleep):
        response1 = mock.MagicMock(spec=requests.Response)
        response1.status_code = http_client.ACCEPTED
        response1.headers = {
            'Retry-After': '5',
            'Location': '/redfish/v1/taskmon/1',
            'Content-Length': 10
        }
        response1.json.return_value = {'Id': 3, 'Name': 'Test'}
        response2 = mock.MagicMock(spec=requests.Response)
        response2.status_code = http_client.BAD_REQUEST
        message = 'Unable to create Volume with given parameters'
        response2.json.return_value = {
            'error': {
                'message': message
            }
        }
        self.request.side_effect = [response1, response1, response2]
        with self.assertRaisesRegex(exceptions.BadRequestError, message):
            self.conn._op('POST', 'http://foo.bar', blocking=True)

    @mock.patch('sushy.connector.time.sleep', autospec=True)
    def test_blocking_with_connect_timeout_tuple(self, mock_sleep):
        # Test that TaskMonitor.wait() receives the read timeout (second value)
        # when timeout is a tuple (connect, read). This verifies that the
        # tuple doesn't cause a TypeError in TaskMonitor.wait().
        self.conn._connect_timeout = 10
        self.conn._default_request_timeout = 60
        response1 = mock.MagicMock(spec=requests.Response)
        response1.status_code = http_client.ACCEPTED
        response1.headers = {
            'Retry-After': '5',
            'Location': '/redfish/v1/taskmon/1',
            'Content-Length': 10
        }
        response1.json.return_value = {'Id': 3, 'Name': 'Test'}
        response2 = mock.MagicMock(spec=requests.Response)
        response2.status_code = http_client.OK
        response2.json.return_value = {}
        self.request.side_effect = [response1, response2]
        # This should not raise - the tuple timeout should be handled correctly
        # by extracting the read timeout for TaskMonitor.wait()
        self.conn._op('POST', 'http://foo.bar', blocking=True)
        # Verify the first request was called with the tuple timeout
        first_call = self.request.call_args_list[0]
        self.assertEqual(first_call[1]['timeout'], (10, 60))

    @mock.patch.object(connector.LOG, 'warning', autospec=True)
    def test_access_error_basic_auth(self, mock_log):
        self.conn._auth.can_refresh_session.return_value = False
        self.conn.set_http_basic_auth('foo', 'bar')
        self.request.return_value.status_code = 403
        mock_response = mock.Mock()
        mock_response.json.side_effect = ValueError('no json')
        mock_response.status_code = 403
        self.request.return_value.json.side_effect = ValueError('no json')

        with self.assertRaisesRegex(exceptions.AccessError,
                                    'unknown error') as cm:
            self.conn._op('GET', 'http://redfish/v1/SessionService')
        exc = cm.exception
        self.assertEqual(http_client.FORBIDDEN, exc.status_code)
        self.conn._auth.authenticate.assert_not_called()
        error_msg = (f'HTTP GET http://redfish/v1/SessionService '
                     f'returned code {exc.status_code}. unknown error '
                     f'Extended information: None')
        mock_log.assert_called_once_with(
            "We have encountered an AccessError when using 'basic' "
            "authentication. %(err)s",
            {'err': error_msg}
        )

    @mock.patch.object(time, 'sleep', autospec=True)
    def test__op_raises_connection_error(self, mock_sleep):

        exception_list = [
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ContentDecodingError,
            requests.exceptions.ReadTimeout,
            requests.exceptions.ConnectTimeout,
            requests.exceptions.SSLError,
            requests.exceptions.ConnectionError,
            requests.exceptions.RequestException,
        ]
        for exc in exception_list:
            self.request.side_effect = exc
            self.assertRaises(exceptions.ConnectionError,
                              self.conn._op,
                              'POST',
                              'http://foo.bar',
                              blocking=True)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_etag_handler_strong_etag_ok(self, mock__op):
        self.headers['If-Match'] = '"3d7b8a7360bf2941d"'
        response = mock.MagicMock(spec=requests.Response)
        response.status_code = http_client.OK
        data = {'Boot': {'BootSourceOverrideTarget': 'Cd',
                         'BootSourceOverrideEnabled': 'Once'}}
        mock__op.return_value = response
        self.conn._etag_handler(path='/redfish/v1/Systems/1',
                                headers=self.headers, data=data,
                                etag=self.headers['If-Match'],
                                blocking=False, timeout=60)
        mock__op.assert_called_once_with(
            self.conn,
            "PATCH",
            '/redfish/v1/Systems/1',
            data={'Boot': {'BootSourceOverrideTarget': 'Cd',
                           'BootSourceOverrideEnabled': 'Once'}},
            headers=dict(self.headers, **{'If-Match': '"3d7b8a7360bf2941d"'}),
            blocking=False,
            timeout=60)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_etag_handler_weak_etag_ok(self, mock__op):
        self.headers['If-Match'] = 'W/"3d7b8a7360bf2941d"'
        response = mock.MagicMock(spec=requests.Response)
        response.status_code = http_client.OK
        data = {'Boot': {'BootSourceOverrideTarget': 'Cd',
                         'BootSourceOverrideEnabled': 'Once'}}
        mock__op.return_value = response
        self.conn._etag_handler(path='/redfish/v1/Systems/1',
                                headers=self.headers, data=data,
                                etag=self.headers['If-Match'],
                                blocking=False, timeout=60)
        mock__op.assert_called_once_with(
            self.conn,
            "PATCH",
            '/redfish/v1/Systems/1',
            data={'Boot': {'BootSourceOverrideTarget': 'Cd',
                           'BootSourceOverrideEnabled': 'Once'}},
            headers=dict(self.headers,
                         **{'If-Match': 'W/"3d7b8a7360bf2941d"'}),
            blocking=False,
            timeout=60)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_etag_handler_no_etag_ok(self, mock__op):
        response = mock.MagicMock(spec=requests.Response)
        response.status_code = http_client.OK
        data = {'Boot': {'BootSourceOverrideTarget': 'Cd',
                         'BootSourceOverrideEnabled': 'Once'}}
        mock__op.return_value = response
        self.conn._etag_handler(path='/redfish/v1/Systems/1',
                                headers=self.headers, data=data,
                                blocking=False, timeout=60)
        mock__op.assert_called_once_with(
            self.conn,
            "PATCH",
            '/redfish/v1/Systems/1',
            data={'Boot': {'BootSourceOverrideTarget': 'Cd',
                           'BootSourceOverrideEnabled': 'Once'}},
            headers=self.headers,
            blocking=False,
            timeout=60)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_etag_handler_weak_etag_fallback_to_strong(self, mock__op):
        self.headers['If-Match'] = 'W/"3d7b8a7360bf2941d"'
        target_uri = '/redfish/v1/Systems/1'
        response_412 = mock.MagicMock(spec=requests.Response)
        response_412.status_code = http_client.PRECONDITION_FAILED
        response_200 = mock.MagicMock(spec=requests.Response)
        response_200.status_code = http_client.OK
        mock__op.side_effect = [
            exceptions.HTTPError(method='PATCH', url=target_uri,
                                 response=response_412),
            response_200]

        data = {'Boot': {'BootSourceOverrideTarget': 'Cd',
                         'BootSourceOverrideEnabled': 'Once'}}
        self.conn._etag_handler(path=target_uri, headers=self.headers,
                                data=data, etag=self.headers['If-Match'],
                                blocking=False, timeout=60)
        mock__op.assert_called_with(
            self.conn,
            "PATCH",
            '/redfish/v1/Systems/1',
            data={'Boot': {'BootSourceOverrideTarget': 'Cd',
                           'BootSourceOverrideEnabled': 'Once'}},
            headers=dict(self.headers, **{'If-Match': '"3d7b8a7360bf2941d"'}),
            blocking=False,
            timeout=60)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_etag_handler_weak_etag_fallback_to_no_etag(self, mock__op):
        self.headers['If-Match'] = 'W/"3d7b8a7360bf2941d"'
        target_uri = '/redfish/v1/Systems/1'
        response_412 = mock.MagicMock(spec=requests.Response)
        response_412.status_code = http_client.PRECONDITION_FAILED
        response_200 = mock.MagicMock(spec=requests.Response)
        response_200.status_code = http_client.OK
        mock__op.side_effect = [
            exceptions.HTTPError(method='PATCH', url=target_uri,
                                 response=response_412),
            exceptions.HTTPError(method='PATCH', url=target_uri,
                                 response=response_412),
            response_200]

        data = {'Boot': {'BootSourceOverrideTarget': 'Cd',
                         'BootSourceOverrideEnabled': 'Once'}}
        self.conn._etag_handler(path=target_uri, headers=self.headers,
                                data=data, etag=self.headers['If-Match'],
                                blocking=False, timeout=60)
        mock__op.assert_called_with(
            self.conn,
            "PATCH",
            '/redfish/v1/Systems/1',
            data={'Boot': {'BootSourceOverrideTarget': 'Cd',
                           'BootSourceOverrideEnabled': 'Once'}},
            headers=self.headers,
            blocking=False,
            timeout=60)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_etag_handler_strong_etag_fallback_to_no_etag(self, mock__op):
        self.headers['If-Match'] = '"3d7b8a7360bf2941d"'
        target_uri = '/redfish/v1/Systems/1'
        response_412 = mock.MagicMock(spec=requests.Response)
        response_412.status_code = http_client.PRECONDITION_FAILED
        response_200 = mock.MagicMock(spec=requests.Response)
        response_200.status_code = http_client.OK
        mock__op.side_effect = [
            exceptions.HTTPError(method='PATCH', url=target_uri,
                                 response=response_412),
            response_200]

        data = {'Boot': {'BootSourceOverrideTarget': 'Cd',
                         'BootSourceOverrideEnabled': 'Once'}}
        self.conn._etag_handler(path=target_uri, headers=self.headers,
                                data=data, etag=self.headers['If-Match'],
                                blocking=False, timeout=60)
        mock__op.assert_called_with(
            self.conn,
            "PATCH",
            '/redfish/v1/Systems/1',
            data={'Boot': {'BootSourceOverrideTarget': 'Cd',
                           'BootSourceOverrideEnabled': 'Once'}},
            headers=self.headers,
            blocking=False,
            timeout=60)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_etag_handler_emptystring_etag(self, mock__op):
        self.headers_no_etag = self.headers.copy()
        target_uri = '/redfish/v1/Systems/1'
        response_200 = mock.MagicMock(spec=requests.Response)
        response_200.status_code = http_client.OK

        data = {'Boot': {'BootSourceOverrideTarget': 'Cd',
                         'BootSourceOverrideEnabled': 'Once'}}
        self.conn._etag_handler(path=target_uri, headers=self.headers,
                                data=data, etag='',
                                blocking=False, timeout=60)
        mock__op.assert_called_with(
            self.conn,
            "PATCH",
            '/redfish/v1/Systems/1',
            data={'Boot': {'BootSourceOverrideTarget': 'Cd',
                           'BootSourceOverrideEnabled': 'Once'}},
            headers=self.headers_no_etag,
            blocking=False,
            timeout=60)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_etag_handler_emptystring_etag_from_headers(self, mock__op):
        self.headers_no_etag = self.headers.copy()
        self.headers['If-Match'] = ''
        target_uri = '/redfish/v1/Systems/1'
        response_200 = mock.MagicMock(spec=requests.Response)
        response_200.status_code = http_client.OK

        data = {'Boot': {'BootSourceOverrideTarget': 'Cd',
                         'BootSourceOverrideEnabled': 'Once'}}
        self.conn._etag_handler(path=target_uri, headers=self.headers,
                                data=data, etag=self.headers['If-Match'],
                                blocking=False, timeout=60)
        mock__op.assert_called_with(
            self.conn,
            "PATCH",
            '/redfish/v1/Systems/1',
            data={'Boot': {'BootSourceOverrideTarget': 'Cd',
                           'BootSourceOverrideEnabled': 'Once'}},
            headers=self.headers_no_etag,
            blocking=False,
            timeout=60)

    @mock.patch.object(connector.Connector, '_op', autospec=True)
    def test_etag_handler_fail_other_exception(self, mock__op):
        self.headers['If-Match'] = 'W/"3d7b8a7360bf2941d"'
        target_uri = '/redfish/v1/Systems/1'
        data = {'Boot': {'BootSourceOverrideTarget': 'Cd',
                         'BootSourceOverrideEnabled': 'Once'}}
        response = mock.MagicMock(spec=requests.Response)
        response.status_code = http_client.FORBIDDEN
        response.message = "boom"
        mock__op.return_value = response
        mock__op.side_effect = \
            exceptions.HTTPError(method='PATCH',
                                 url=target_uri,
                                 response=response)
        self.assertRaises(exceptions.HTTPError, self.conn._etag_handler,
                          'PATCH', target_uri, data,
                          self.headers,
                          blocking=False, timeout=60)

    @mock.patch.object(time, 'sleep', autospec=True)
    def test_retry_on_connection_error(self, mock_sleep):
        self.request.side_effect = [
            requests.exceptions.ConnectionError("temporary issue"),
            mock.Mock(status_code=200, headers={}, json=lambda: {})
        ]

        target_uri = '/redfish/v1/Systems/1'
        result = self.conn.get(target_uri)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.request.call_count, 2)

    @mock.patch.object(time, 'sleep', autospec=True)
    def test_raises_after_max_retries(self, mock_sleep):
        target_uri = '/redfish/v1/Systems/1'
        self.request.side_effect = requests.exceptions.ConnectTimeout(
            "timeout")
        self.assertRaises(exceptions.ConnectionError, self.conn.get,
                          target_uri)
        self.assertEqual(self.request.call_count,
                         self.conn._server_side_retries)

    @mock.patch.object(time, 'sleep', autospec=True)
    def test_ssl_error_not_retried(self, mock_sleep):
        """Test that SSL errors are not retried."""
        target_uri = '/redfish/v1/Systems/1'
        self.request.side_effect = requests.exceptions.SSLError(
            "SSL handshake failed")
        self.assertRaises(exceptions.ConnectionError, self.conn.get,
                          target_uri)
        # SSL errors should fail immediately without retries
        self.assertEqual(self.request.call_count, 1)
        # Sleep should not be called since there are no retries
        mock_sleep.assert_not_called()


class RetryAuthenticationLimitTestCase(base.TestCase):

    def _check_refresh_limit(self, status, method):
        conn = connector.Connector('https://bmc.example',
                                   server_side_retries=1)
        auth = mock.Mock()
        conn.set_auth(auth)
        unauthorized = requests.Response()
        unauthorized.status_code = 401
        unauthorized._content = b'{}'
        retry = requests.Response()
        retry.status_code = status
        retry._content = b'{"error": {"message": "SYS518 retry later"}}'
        responses = [unauthorized, retry, unauthorized]
        with mock.patch.object(conn._session, 'request', autospec=True,
                               side_effect=responses) as request, mock.patch(
                                   'time.sleep', autospec=True):
            self.assertRaises(
                exceptions.AccessError, conn._op, method, '/resource',
                headers={'Accept-Encoding': 'identity'})
        self.assertEqual(3, request.call_count)
        auth.refresh_session.assert_called_once_with()

    def test_server_error_after_refresh_does_not_allow_another_refresh(self):
        self._check_refresh_limit(500, 'GET')

    def test_bad_request_after_refresh_does_not_allow_another_refresh(self):
        self._check_refresh_limit(400, 'POST')

    def test_encoding_retry_after_refresh_does_not_allow_another_refresh(self):
        self._check_refresh_limit(406, 'GET')


class TLSHttpAdapterTestCase(base.TestCase):

    def test_init_with_tls_settings(self):
        adapter = connector.TLSHttpAdapter(
            tls_min_version='1.3',
            tls_ciphers='ECDHE-RSA-AES256-GCM-SHA384')
        self.assertEqual(adapter.tls_min_version, '1.3')
        self.assertEqual(adapter.tls_ciphers,
                         'ECDHE-RSA-AES256-GCM-SHA384')

    def test_init_without_tls_settings(self):
        adapter = connector.TLSHttpAdapter()
        self.assertIsNone(adapter.tls_min_version)
        self.assertIsNone(adapter.tls_ciphers)


class ConnectorTLSTestCase(base.TestCase):

    @mock.patch.object(sushy_auth, 'SessionOrBasicAuth', autospec=True)
    def test_connector_with_tls_min_version_1_3(self, mock_auth):
        mock_auth.get_session_key.return_value = None
        conn = connector.Connector(
            'https://foo.bar:1234',
            tls_min_version='1.3',
            verify=True)
        # Verify adapter is mounted
        adapter = conn._session.get_adapter('https://foo.bar:1234')
        self.assertIsInstance(adapter, connector.TLSHttpAdapter)
        self.assertEqual(adapter.tls_min_version, '1.3')

    @mock.patch.object(sushy_auth, 'SessionOrBasicAuth', autospec=True)
    def test_connector_with_tls_min_version_1_2(self, mock_auth):
        mock_auth.get_session_key.return_value = None
        conn = connector.Connector(
            'https://foo.bar:1234',
            tls_min_version='1.2',
            verify=True)
        # Verify adapter is mounted
        adapter = conn._session.get_adapter('https://foo.bar:1234')
        self.assertIsInstance(adapter, connector.TLSHttpAdapter)
        self.assertEqual(adapter.tls_min_version, '1.2')

    @mock.patch.object(sushy_auth, 'SessionOrBasicAuth', autospec=True)
    def test_connector_with_tls_min_version_1_1(self, mock_auth):
        mock_auth.get_session_key.return_value = None
        conn = connector.Connector(
            'https://foo.bar:1234',
            tls_min_version='1.1',
            verify=True)
        # Verify adapter is mounted
        adapter = conn._session.get_adapter('https://foo.bar:1234')
        self.assertIsInstance(adapter, connector.TLSHttpAdapter)
        self.assertEqual(adapter.tls_min_version, '1.1')

    @mock.patch.object(sushy_auth, 'SessionOrBasicAuth', autospec=True)
    def test_connector_with_tls_ciphers(self, mock_auth):
        mock_auth.get_session_key.return_value = None
        conn = connector.Connector(
            'https://foo.bar:1234',
            tls_ciphers='ECDHE-RSA-AES256-GCM-SHA384',
            verify=True)
        # Verify adapter is mounted
        adapter = conn._session.get_adapter('https://foo.bar:1234')
        self.assertIsInstance(adapter, connector.TLSHttpAdapter)
        self.assertEqual(adapter.tls_ciphers,
                         'ECDHE-RSA-AES256-GCM-SHA384')

    @mock.patch.object(sushy_auth, 'SessionOrBasicAuth', autospec=True)
    def test_connector_without_tls_settings(self, mock_auth):
        mock_auth.get_session_key.return_value = None
        conn = connector.Connector(
            'https://foo.bar:1234',
            verify=True)
        # Default adapter should not be TLSHttpAdapter
        adapter = conn._session.get_adapter('https://foo.bar:1234')
        self.assertNotIsInstance(adapter, connector.TLSHttpAdapter)

    def test_adapter_with_invalid_tls_version(self):
        self.assertRaisesRegex(
            ValueError,
            "tls_min_version must be '1.1', '1.2', or '1.3'",
            connector.TLSHttpAdapter,
            tls_min_version='1.0')

    def test_adapter_with_invalid_ciphers(self):
        self.assertRaisesRegex(
            ValueError,
            "Invalid cipher specification",
            connector.TLSHttpAdapter,
            tls_ciphers='INVALID_CIPHER')

    @mock.patch.object(sushy_auth, 'SessionOrBasicAuth', autospec=True)
    def test_connector_with_tls_and_verify_false(self, mock_auth):
        mock_auth.get_session_key.return_value = None
        # This should not raise an error
        conn = connector.Connector(
            'https://foo.bar:1234',
            tls_min_version='1.1',
            verify=False)
        # Verify adapter is mounted and has verify=False
        adapter = conn._session.get_adapter('https://foo.bar:1234')
        self.assertIsInstance(adapter, connector.TLSHttpAdapter)
        self.assertEqual(adapter.tls_min_version, '1.1')
        self.assertFalse(adapter.verify)
