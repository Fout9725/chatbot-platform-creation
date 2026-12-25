"""Tests for shared.geo_common utilities (no DB required)."""
import json
import time
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# Must set GEO_JWT_SECRET before importing geo_common
os.environ['GEO_JWT_SECRET'] = 'test-secret-for-testing-only'
os.environ['DATABASE_URL'] = 'postgresql://test:test@localhost:5432/test'

from shared.geo_common import (
    GEO_JWT_SECRET, b64url_decode, b64url, jwt_decode, cors_headers, resp,
    extract_domain,
)


def test_b64url_roundtrip():
    data = b'hello world'
    encoded = b64url(data)
    decoded = b64url_decode(encoded)
    assert decoded == data, f'Expected {data}, got {decoded}'


def test_b64url_decode_padding():
    assert b64url_decode('aGVsbG8') == b'hello'
    assert b64url_decode('aGVsbG8=') == b'hello'
    assert b64url_decode('aGVsbG8==') == b'hello'


def test_jwt_decode_valid():
    """Create a valid JWT and decode it."""
    import hmac
    import hashlib
    header = b64url(json.dumps({'alg': 'HS256', 'typ': 'JWT'}).encode())
    payload_data = {'sub': 'user1', 'tid': 'tenant1', 'exp': int(time.time()) + 3600}
    payload = b64url(json.dumps(payload_data).encode())
    sig_input = f'{header}.{payload}'.encode()
    sig = b64url(hmac.new(GEO_JWT_SECRET.encode(), sig_input, hashlib.sha256).digest())
    token = f'{header}.{payload}.{sig}'

    result = jwt_decode(token)
    assert result is not None
    assert result['sub'] == 'user1'
    assert result['tid'] == 'tenant1'


def test_jwt_decode_expired():
    import hmac
    import hashlib
    header = b64url(json.dumps({'alg': 'HS256', 'typ': 'JWT'}).encode())
    payload_data = {'sub': 'user1', 'tid': 'tenant1', 'exp': int(time.time()) - 3600}
    payload = b64url(json.dumps(payload_data).encode())
    sig_input = f'{header}.{payload}'.encode()
    sig = b64url(hmac.new(GEO_JWT_SECRET.encode(), sig_input, hashlib.sha256).digest())
    token = f'{header}.{payload}.{sig}'

    result = jwt_decode(token)
    assert result is None, 'Expired token should return None'


def test_jwt_decode_invalid_signature():
    import hmac
    import hashlib
    header = b64url(json.dumps({'alg': 'HS256', 'typ': 'JWT'}).encode())
    payload = b64url(json.dumps({'sub': 'user1', 'tid': 'tenant1', 'exp': int(time.time()) + 3600}).encode())
    # Sign with wrong secret
    wrong_secret = 'wrong-secret'
    sig_input = f'{header}.{payload}'.encode()
    sig = b64url(hmac.new(wrong_secret.encode(), sig_input, hashlib.sha256).digest())
    token = f'{header}.{payload}.{sig}'

    result = jwt_decode(token)
    assert result is None, 'Token with wrong signature should return None'


def test_jwt_decode_malformed():
    assert jwt_decode('not.a.token') is None
    assert jwt_decode('') is None
    assert jwt_decode('a.b') is None


def test_cors_headers():
    h = cors_headers()
    assert h['Access-Control-Allow-Origin'] == 'http://localhost:5173'
    h2 = cors_headers('http://localhost:5173')
    assert h2['Access-Control-Allow-Origin'] == 'http://localhost:5173'
    h3 = cors_headers('https://evil.com')
    assert h3['Access-Control-Allow-Origin'] == 'http://localhost:5173'  # falls back to default
    assert h['Access-Control-Allow-Methods'] == 'GET, POST, PUT, DELETE, OPTIONS'
    assert h['Content-Type'] == 'application/json'


def test_resp_format():
    r = resp(200, {'ok': True})
    assert r['statusCode'] == 200
    assert r['isBase64Encoded'] is False
    body = json.loads(r['body'])
    assert body == {'ok': True}


def test_resp_error():
    r = resp(401, {'error': 'unauthorized'})
    assert r['statusCode'] == 401
    body = json.loads(r['body'])
    assert body['error'] == 'unauthorized'


def test_extract_domain():
    assert extract_domain('https://www.example.com/page') == 'example.com'
    assert extract_domain('http://example.com') == 'example.com'
    assert extract_domain('https://sub.domain.org/path?q=1') == 'sub.domain.org'
    assert extract_domain('not-a-url') == ''
    assert extract_domain('') == ''


def test_extract_domain_www_variants():
    assert extract_domain('https://WWW.EXAMPLE.COM') == 'example.com'
    assert extract_domain('https://www.example.co.uk') == 'example.co.uk'


if __name__ == '__main__':
    test_b64url_roundtrip()
    test_b64url_decode_padding()
    test_jwt_decode_valid()
    test_jwt_decode_expired()
    test_jwt_decode_invalid_signature()
    test_jwt_decode_malformed()
    test_cors_headers()
    test_resp_format()
    test_resp_error()
    test_extract_domain()
    test_extract_domain_www_variants()
    print('All tests passed!')
