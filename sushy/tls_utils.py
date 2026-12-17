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

"""TLS helpers for connections to Redfish BMCs.

These are independent of the HTTP library in use so that the same
:class:`ssl.SSLContext` can be handed to any of them.
"""

import errno
import os
import ssl

TLS_VERSION_MAP: dict[str, ssl.TLSVersion] = {
    '1.1': ssl.TLSVersion.TLSv1_1,
    '1.2': ssl.TLSVersion.TLSv1_2,
    '1.3': ssl.TLSVersion.TLSv1_3,
}
"""Supported values of ``tls_min_version``.

TLS 1.1 is deprecated and should only be used for compatibility with
legacy BMC hardware.
"""


def check_tls_version_supported(version_str: str,
                                ctx: ssl.SSLContext) -> None:
    """Validate that the requested minimum TLS version can be used.

    Checks both the OpenSSL build and the runtime crypto policy, so that
    an unusable setting fails with a clear message up front rather than
    with an opaque SSL error on the first request.

    Adapted from ``check_tls_version_supported`` in Ironic's
    ``ironic/common/tls_utils.py``. Unlike that version, this one only
    requires *some* version at or above the requested minimum to be
    available: a minimum of TLS 1.2 still works on an OpenSSL build
    without TLS 1.2, as long as it has TLS 1.3. This also avoids relying
    on the ``ssl.HAS_TLSv1_2`` flag alone, which some Python and OpenSSL
    4 combinations report as unset even though TLS 1.2 works.

    :param version_str: The minimum TLS version, one of the keys of
        :data:`TLS_VERSION_MAP`.
    :param ctx: The context the version will be applied to, whose
        ``maximum_version`` reflects the system crypto policy.
    :raises: ValueError if the version is not one sushy supports.
    :raises: RuntimeError if the installed OpenSSL or the system crypto
        policy does not allow the version.
    """
    try:
        version = TLS_VERSION_MAP[version_str]
    except KeyError:
        raise ValueError(
            "tls_min_version must be '1.1', '1.2', or '1.3', "
            f"got: {version_str}") from None

    if not any(getattr(ssl, f'HAS_{candidate.name}', False)
               for candidate in TLS_VERSION_MAP.values()
               if candidate >= version):
        raise RuntimeError(
            f"Neither TLS {version_str} nor any newer version is supported "
            "by the installed version of OpenSSL.")

    max_version = ctx.maximum_version
    if (max_version != ssl.TLSVersion.MAXIMUM_SUPPORTED
            and version > max_version):
        raise RuntimeError(
            f"TLS {version_str} exceeds the maximum TLS version allowed by "
            "the system crypto policy.")


def build_ssl_context(
        verify: bool | str = True,
        tls_min_version: str | None = None,
        tls_ciphers: str | None = None,
) -> ssl.SSLContext:
    """Create an :class:`ssl.SSLContext` for connecting to a BMC.

    The context starts from :func:`ssl.create_default_context`, so the
    system's trusted CA certificates are loaded and the usual secure
    defaults apply. A bare ``ssl.SSLContext`` would load no CA
    certificates at all, which makes every verified connection fail
    unless the HTTP library happens to load them separately.

    :param verify: ``True`` to verify the BMC certificate against the
        system CA certificates, ``False`` to disable verification, or the
        path to a CA bundle file or directory to verify against instead.
        Only ``False`` disables verification: a path, including an empty
        one, must exist.
    :param tls_min_version: Minimum TLS version, one of the keys of
        :data:`TLS_VERSION_MAP`, or None for the default.
    :param tls_ciphers: Colon-separated list of allowed cipher suites in
        OpenSSL format, or None for the default.
    :returns: The configured context.
    :raises: FileNotFoundError if ``verify`` is a path that does not exist.
    :raises: ValueError on an invalid TLS version or cipher specification.
    :raises: RuntimeError if the requested TLS version is not usable on
        this system.
    """
    if isinstance(verify, str):
        # An empty path is treated like any other missing path, rather than
        # as false: an unset CA path option must not silently disable
        # certificate verification.
        if not os.path.exists(verify):
            raise FileNotFoundError(
                errno.ENOENT, 'CA certificate file or directory not found',
                verify)
        if os.path.isdir(verify):
            ctx = ssl.create_default_context(capath=verify)
        else:
            ctx = ssl.create_default_context(cafile=verify)
    else:
        ctx = ssl.create_default_context()

    if verify is False:
        # check_hostname must be disabled before verify_mode can be relaxed.
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

    if tls_min_version:
        check_tls_version_supported(tls_min_version, ctx)
        ctx.minimum_version = TLS_VERSION_MAP[tls_min_version]

    if tls_ciphers:
        try:
            ctx.set_ciphers(tls_ciphers)
        except ssl.SSLError as e:
            raise ValueError(f"Invalid cipher specification: {e!s}") from e

    return ctx
