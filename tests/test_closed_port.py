"""The port that stands for an unreachable server stays nobody's during a test.

Parallel workers start stub servers all the time. One of them must not get the
port that another worker expects to be closed.
"""

import socket

import pytest


def test_nobody_answers_at_the_closed_port(closed_port: int) -> None:
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", closed_port), timeout=4)


def test_no_other_server_can_take_the_closed_port(closed_port: int) -> None:
    with socket.socket() as other:
        with pytest.raises(OSError):
            other.bind(("127.0.0.1", closed_port))
