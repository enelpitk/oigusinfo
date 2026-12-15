import socket

import pytest

from lawdb.serve import make_socket


def test_dual_stack_socket_accepts_ipv4_and_ipv6():
    s = make_socket(0)
    s.listen()
    port = s.getsockname()[1]
    try:
        if s.family != socket.AF_INET6:
            pytest.skip("IPv6 pole selles keskkonnas")
        for fam, host in [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")]:
            c = socket.socket(fam)
            c.settimeout(3)
            c.connect((host, port))
            c.close()
    finally:
        s.close()
