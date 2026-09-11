"""Shared fixtures for integration tests -- TcpFakeServer with Lua support.

Uses fakeredis.TcpFakeServer to provide a real TCP Redis server backed by
fakeredis. This gives integration tests a real redis.Redis client (not a
FakeRedis object) while still running Lua scripts via the fakeredis[lua]
extra. Pattern adopted from aethon-deadlock.
"""

import threading

import pytest
import redis
from fakeredis import TcpFakeServer


@pytest.fixture(scope="session")
def fake_redis_server():
    """Session-scoped TcpFakeServer bound to an auto-assigned port."""
    server = TcpFakeServer(("127.0.0.1", 0))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()


@pytest.fixture()
def redis_client(fake_redis_server):
    """Per-test Redis client. Flushes DB after each test for isolation."""
    host, port = fake_redis_server.server_address
    client = redis.Redis(host=host, port=port, db=0, decode_responses=False, protocol=3)
    yield client
    client.flushdb()
    client.close()


@pytest.fixture()
def async_redis_client(fake_redis_server):
    """Per-test async Redis client. Flushes DB after each test for isolation."""
    host, port = fake_redis_server.server_address
    client = redis.asyncio.Redis(host=host, port=port, db=0, decode_responses=False, protocol=3)
    yield client
