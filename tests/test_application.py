import io
import json
import tempfile
import unittest
from http.cookies import SimpleCookie
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode
from wsgiref.util import setup_testing_defaults

from app.controllers.application import Application
from app.controllers.sessions import SESSION_SECONDS, SessionStore

PASSWORD = 'sênha-forte'


class Response:
    def __init__(self, status, headers, body):
        self.status = int(status.split()[0])
        self.headers = headers
        self.text = body.decode('utf-8')

    @property
    def json(self):
        return json.loads(self.text)


class Client:
    """Navegador mínimo: chama a aplicação WSGI e guarda os cookies."""

    def __init__(self, web):
        self.web = web
        self.cookies = {}

    def request(self, method, path, body='', content_type='', scheme='http'):
        data = body.encode()
        environ = {
            'REQUEST_METHOD': method,
            'PATH_INFO': path,
            'CONTENT_TYPE': content_type,
            'CONTENT_LENGTH': str(len(data)),
            'HTTP_COOKIE': '; '.join(f'{k}={v}' for k, v in self.cookies.items()),
            'SERVER_PROTOCOL': 'HTTP/1.1',
            'wsgi.input': io.BytesIO(data),
            'wsgi.url_scheme': scheme,
        }
        setup_testing_defaults(environ)
        captured = []
        chunks = self.web(environ, lambda status, headers, exc=None: captured.extend((status, headers)))
        status, headers = captured
        for name, value in headers:
            if name == 'Set-Cookie':
                for key, morsel in SimpleCookie(value).items():
                    self.cookies[key] = morsel.value
        return Response(status, dict(headers), b''.join(chunks))

    def get(self, path):
        return self.request('GET', path)

    def form(self, path, scheme='http', **fields):
        return self.request('POST', path, urlencode(fields), 'application/x-www-form-urlencoded', scheme)

    def post_json(self, path, body):
        text = body if isinstance(body, str) else json.dumps(body)
        return self.request('POST', path, text, 'application/json')


class ApplicationTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.web = Application(Path(folder.name) / 'accounts.json').web
        self.ana = self.register('João', 'ana@example.com')

    def register(self, first_name, email, **overrides):
        client = Client(self.web)
        client.response = client.form('/register', **{
            'firstName': first_name,
            'lastName': 'Souza',
            'registerEmail': email,
            'registerPassword': PASSWORD,
            'registerConfirmPassword': PASSWORD,
            'registerDob': '1990-01-01',
        } | overrides)
        return client

    def account_id(self, client):
        return client.get('/home').text.split('Conta ')[1][:6]

    def test_register_logs_in_and_keeps_accents(self):
        self.assertEqual(self.ana.response.status, 303)
        page = self.ana.get('/home')
        self.assertIn('João Souza', page.text)
        self.assertIn('R$ 0,00', page.text)
        self.assertEqual(page.headers['Cache-Control'], 'no-store')

    def test_register_reports_errors_and_escapes_input(self):
        duplicated = self.register('<script>', 'ana@example.com').response
        self.assertEqual(duplicated.status, 409)
        self.assertIn('já está em uso', duplicated.text)
        self.assertNotIn('<script>"', duplicated.text)
        self.assertIn('&lt;script&gt;', duplicated.text)

        for override in ({'registerDob': ''}, {'registerDob': '2020-01-01'}, {'firstName': ' '},
                         {'registerConfirmPassword': 'diferente'}):
            with self.subTest(override=override):
                response = self.register('Bia', 'bia@example.com', **override).response
                self.assertEqual(response.status, 400)

    def test_login_and_logout(self):
        client = Client(self.web)
        failed = client.form('/index', username='ana@example.com', password='errada')
        self.assertEqual(failed.status, 401)
        self.assertIn('E-mail ou senha incorretos', failed.text)

        self.assertEqual(client.form('/index', username='ana@example.com', password=PASSWORD).status, 303)
        self.assertEqual(client.get('/home').status, 200)
        stolen_cookies = dict(client.cookies)
        client.form('/logout')
        client.cookies = stolen_cookies
        self.assertEqual(client.get('/home').status, 303)
        self.assertEqual(self.ana.get('/home').status, 200)

    def test_session_cookie_attributes(self):
        login = {'username': 'ana@example.com', 'password': PASSWORD}
        cookie = Client(self.web).form('/index', **login).headers['Set-Cookie']
        self.assertIn('HttpOnly', cookie)
        self.assertIn('SameSite=lax', cookie)
        self.assertNotIn('Secure', cookie)
        self.assertIn('Secure', Client(self.web).form('/index', scheme='https', **login).headers['Set-Cookie'])

    def test_forged_cookie_has_no_access(self):
        intruder = Client(self.web)
        intruder.cookies['session_id'] = 'forjado'
        for path in ('/home', '/deposito', '/saque', '/transferencia', '/settings'):
            self.assertEqual(intruder.get(path).status, 303, path)
        for path in ('/deposito', '/saque', '/transferencia', '/update_profile', '/update_password',
                     '/delete_account'):
            self.assertEqual(intruder.post_json(path, {}).status, 401, path)

    def test_account_pages_render(self):
        for path in ('/deposito', '/saque', '/transferencia', '/settings'):
            self.assertEqual(self.ana.get(path).status, 200, path)

    def test_full_operation_flow(self):
        bia = self.register('Bia', 'bia@example.com')
        deposit = self.ana.post_json('/deposito', {'amount': '1000.10'})
        self.assertEqual((deposit.status, deposit.json['new_balance']), (200, '1000.10'))
        self.assertEqual(self.ana.post_json('/saque', {'amount': 0.1}).json['new_balance'], '1000.00')

        transfer = {'destinationAccount': self.account_id(bia), 'amount': '250.00'}
        self.assertEqual(self.ana.post_json('/transferencia', transfer).json['new_balance'], '750.00')
        self.assertIn('R$ 250,00', bia.get('/home').text)

    def test_operation_errors_use_http_status(self):
        cases = [
            ('/saque', {'amount': '1.00'}, 409),
            ('/deposito', {'amount': -1}, 400),
            ('/deposito', {}, 400),
            ('/deposito', '{"amount": NaN}', 400),
            ('/deposito', '[1]', 400),
            ('/deposito', '{', 400),
            ('/transferencia', {'destinationAccount': '000000', 'amount': 1}, 404),
            ('/transferencia', {'destinationAccount': self.account_id(self.ana), 'amount': 1}, 400),
        ]
        for path, body, status in cases:
            with self.subTest(path=path, body=body):
                response = self.ana.post_json(path, body)
                self.assertEqual(response.status, status)
                self.assertFalse(response.json['success'])
                self.assertTrue(response.json['message'])
        self.assertIn('R$ 0,00', self.ana.get('/home').text)

    def test_update_profile(self):
        profile = {'firstName': 'Ana', 'lastName': 'Lima', 'email': 'nova@example.com', 'dob': '1991-02-03'}
        self.assertEqual(self.ana.post_json('/update_profile', profile).status, 200)
        self.assertIn('Ana Lima', self.ana.get('/home').text)

    def test_password_change_ends_other_sessions(self):
        other = Client(self.web)
        other.form('/index', username='ana@example.com', password=PASSWORD)
        body = {'currentPassword': PASSWORD, 'newPassword': 'nova-sênha', 'confirmPassword': 'nova-sênha'}
        self.assertEqual(self.ana.post_json('/update_password', body).status, 200)
        self.assertEqual(self.ana.get('/home').status, 200)
        self.assertEqual(other.get('/home').status, 303)
        self.assertEqual(other.form('/index', username='ana@example.com', password='nova-sênha').status, 303)

    def test_delete_account(self):
        self.assertTrue(self.ana.post_json('/delete_account', {}).json['success'])
        self.assertEqual(self.ana.get('/home').status, 303)
        login = Client(self.web).form('/index', username='ana@example.com', password=PASSWORD)
        self.assertEqual(login.status, 401)

    def test_unexpected_failure_does_not_expose_details(self):
        with patch('app.models.data_record.os.replace', side_effect=OSError('segredo')), \
                patch('sys.stderr', io.StringIO()):
            response = self.ana.post_json('/deposito', {'amount': 1})
        self.assertEqual(response.status, 500)
        self.assertNotIn('segredo', response.text)
        self.assertEqual(self.ana.get('/inexistente').status, 404)
        self.assertEqual(self.ana.get('/static/../application.py').status, 403)


class SessionStoreTest(unittest.TestCase):
    def test_session_expires(self):
        now = [0]
        sessions = SessionStore(clock=lambda: now[0])
        session_id = sessions.create('123ABC')
        self.assertEqual(sessions.account_id(session_id), '123ABC')
        now[0] = SESSION_SECONDS
        self.assertIsNone(sessions.account_id(session_id))
        self.assertIsNone(sessions.account_id(None))
