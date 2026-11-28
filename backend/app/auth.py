"""Temporary shared tester access. Passwords only travel in HTTPS Authorization headers."""
import base64
import binascii
import hmac
import time
from collections import OrderedDict

from fastapi import APIRouter
from starlette.responses import JSONResponse

from app import config

router = APIRouter()


@router.get('/v1/auth')
def verify_access():
    # AuthenticationMiddleware checks this just like every other /v1 endpoint.
    return {'ok': True}


def accepts(header: str, password: str) -> bool:
    scheme, _, encoded = header.partition(' ')
    if scheme.lower() != 'basic' or not password:
        return False
    try:
        username, separator, supplied = base64.b64decode(encoded, validate=True).partition(b':')
    except (ValueError, binascii.Error):
        return False
    return (username == b'tester' and bool(separator)
            and hmac.compare_digest(supplied, password.encode('utf-8')))


class AuthenticationMiddleware:
    def __init__(self, app):
        self.app = app
        self.failures = OrderedDict()

    async def __call__(self, scope, receive, send):
        path = scope.get('path', '')
        protected = path == '/v1' or path.startswith('/v1/') or path in ('/docs', '/redoc', '/openapi.json')
        if scope['type'] not in ('http', 'websocket') or not protected:
            return await self.app(scope, receive, send)
        password = config.key('COSTAR_TEST_PASSWORD')
        headers = dict(scope.get('headers', []))
        header = headers.get(b'authorization', b'').decode('latin-1')
        peer = (scope.get('client') or ('unknown',))[0]
        now = time.monotonic()
        count, until = self.failures.get(peer, (0, 0))
        limited = now < until and count >= 10
        if not limited and accepts(header, password):
            self.failures.pop(peer, None)
            return await self.app(scope, receive, send)
        if not password:
            status, detail = 503, 'Tester access is not configured.'
        elif limited:
            status, detail = 429, 'Too many attempts. Please try again in a minute.'
        else:
            count = count + 1 if now < until else 1
            self.failures[peer] = (count, until if now < until else now + 60)
            self.failures.move_to_end(peer)
            if len(self.failures) > 4096:
                self.failures.popitem(last=False)
            status, detail = 401, 'Testing password required.'
        if scope['type'] == 'websocket':
            return await send({'type': 'websocket.close', 'code': 1008})
        response = JSONResponse({'detail': detail}, status_code=status, headers={
            'WWW-Authenticate': 'Basic realm="Co-Star testing", charset="UTF-8"',
            'Cache-Control': 'no-store',
            **({'Retry-After': '60'} if status == 429 else {}),
        })
        await response(scope, receive, send)
