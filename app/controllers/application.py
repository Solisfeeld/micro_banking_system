from functools import wraps
from pathlib import Path

from bottle import Bottle, HTTPError, redirect, request, response, static_file, template

from app.controllers.sessions import SESSION_SECONDS, SessionStore
from app.errors import (
    AccountNotFoundError,
    AuthenticationError,
    BankError,
    EmailInUseError,
    InsufficientFundsError,
    ValidationError,
)
from app.models.bank import Bank
from app.models.data_record import DataRecord
from app.money import format_brl, to_decimal_string

APP_DIR = Path(__file__).resolve().parents[1]
SESSION_COOKIE = 'session_id'

ERROR_STATUS = {
    ValidationError: 400,
    AuthenticationError: 401,
    AccountNotFoundError: 404,
    EmailInUseError: 409,
    InsufficientFundsError: 409,
}


def render(view, **context):
    # Impede que o navegador reexiba dados da conta depois do logout.
    response.set_header('Cache-Control', 'no-store')
    return template(view, template_lookup=[str(APP_DIR / 'views')], **context)


def json_body():
    try:
        body = request.json
    except HTTPError as error:
        if error.status_code != 400:
            raise
        body = None
    if not isinstance(body, dict):
        raise ValidationError('Envie um objeto JSON válido.')
    return body


def json_endpoint(handler):
    """Converte erros de negócio em respostas JSON com o código HTTP adequado."""

    @wraps(handler)
    def wrapper(*args, **kwargs):
        try:
            return {'success': True, **handler(*args, **kwargs)}
        except BankError as error:
            response.status = ERROR_STATUS[type(error)]
            return {'success': False, 'message': str(error)}

    return wrapper


class Application:
    """Rotas HTTP: autentica a sessão, chama o banco e monta a resposta."""

    def __init__(self, data_file):
        self.bank = Bank(DataRecord(data_file))
        self.sessions = SessionStore()
        self.web = Bottle()
        self._register_routes()

    def _register_routes(self):
        web = self.web
        web.default_error_handler = self.error_page
        web.get('/static/<filepath:path>', callback=self.static)

        web.get(['/', '/index'], callback=self.login_page)
        web.post('/index', callback=self.login)
        web.get('/register', callback=self.register_page)
        web.post('/register', callback=self.register)
        web.post('/logout', callback=self.logout)

        for path, view in {
            '/home': 'home',
            '/deposito': 'deposito',
            '/saque': 'saque',
            '/transferencia': 'transferencia',
            '/settings': 'settings',
        }.items():
            web.get(path, callback=lambda view=view: self.account_page(view))

        web.post('/deposito', callback=json_endpoint(self.deposit))
        web.post('/saque', callback=json_endpoint(self.withdraw))
        web.post('/transferencia', callback=json_endpoint(self.transfer))
        web.post('/update_profile', callback=json_endpoint(self.update_profile))
        web.post('/update_password', callback=json_endpoint(self.update_password))
        web.post('/delete_account', callback=json_endpoint(self.delete_account))

    # Sessão

    def _session_account_id(self):
        return self.sessions.account_id(request.get_cookie(SESSION_COOKIE))

    def _require_account_id(self):
        account_id = self._session_account_id()
        if account_id is None:
            raise AuthenticationError('Sessão expirada. Entre novamente.')
        return account_id

    def _start_session(self, account):
        response.set_cookie(
            SESSION_COOKIE,
            self.sessions.create(account.bank_account_id),
            path='/',
            max_age=SESSION_SECONDS,
            httponly=True,
            samesite='lax',
            secure=request.urlparts.scheme == 'https',
        )

    # Páginas

    def static(self, filepath):
        return static_file(filepath, root=str(APP_DIR / 'static'))

    def account_page(self, view):
        account_id = self._session_account_id()
        if account_id is None:
            redirect('/')
        account = self.bank.get_account(account_id)
        return render(view, account=account, balance=format_brl(account.balance_cents))

    def error_page(self, error):
        if error.status_code == 404:
            message = 'Página não encontrada.'
        else:
            message = 'Não foi possível concluir a solicitação.'
        return render('error', message=message)

    def login_page(self):
        return render('index', error=None, email='')

    def login(self):
        email = request.forms.getunicode('username', '')
        password = request.forms.getunicode('password', '')
        try:
            account = self.bank.authenticate(email, password)
        except AuthenticationError as error:
            response.status = 401
            return render('index', error=str(error), email=email)
        self._start_session(account)
        redirect('/home')

    def register_page(self):
        return render('register', error=None, form={})

    def register(self):
        fields = ('firstName', 'lastName', 'registerEmail', 'registerDob')
        form = {field: request.forms.getunicode(field, '') for field in fields}
        try:
            account = self.bank.register(
                first_name=form['firstName'],
                last_name=form['lastName'],
                email=form['registerEmail'],
                password=request.forms.getunicode('registerPassword', ''),
                confirmation=request.forms.getunicode('registerConfirmPassword', ''),
                dob=form['registerDob'],
            )
        except BankError as error:
            response.status = ERROR_STATUS[type(error)]
            return render('register', error=str(error), form=form)
        self._start_session(account)
        redirect('/home')

    def logout(self):
        self.sessions.revoke(request.get_cookie(SESSION_COOKIE))
        response.delete_cookie(SESSION_COOKIE, path='/')
        redirect('/')

    # Operações (JSON)

    def deposit(self):
        account_id = self._require_account_id()
        account = self.bank.deposit(account_id, json_body().get('amount'))
        return self._operation_result('Depósito realizado com sucesso.', account)

    def withdraw(self):
        account_id = self._require_account_id()
        account = self.bank.withdraw(account_id, json_body().get('amount'))
        return self._operation_result('Saque realizado com sucesso.', account)

    def transfer(self):
        account_id = self._require_account_id()
        body = json_body()
        account = self.bank.transfer(account_id, body.get('destinationAccount'), body.get('amount'))
        return self._operation_result('Transferência realizada com sucesso.', account)

    @staticmethod
    def _operation_result(message, account):
        return {'message': message, 'new_balance': to_decimal_string(account.balance_cents)}

    def update_profile(self):
        account_id = self._require_account_id()
        body = json_body()
        self.bank.update_profile(
            account_id,
            first_name=body.get('firstName'),
            last_name=body.get('lastName'),
            email=body.get('email'),
            dob=body.get('dob'),
        )
        return {'message': 'Perfil atualizado com sucesso.'}

    def update_password(self):
        account_id = self._require_account_id()
        body = json_body()
        account = self.bank.update_password(
            account_id,
            current=body.get('currentPassword'),
            new=body.get('newPassword'),
            confirmation=body.get('confirmPassword'),
        )
        # A troca de senha encerra as sessões abertas em outros dispositivos.
        self.sessions.revoke_account(account_id)
        self._start_session(account)
        return {'message': 'Senha atualizada com sucesso.'}

    def delete_account(self):
        account_id = self._require_account_id()
        self.bank.delete_account(account_id)
        self.sessions.revoke_account(account_id)
        response.delete_cookie(SESSION_COOKIE, path='/')
        return {'message': 'Conta deletada com sucesso.'}
