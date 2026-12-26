from pathlib import Path

from bottle import run

from app.controllers.application import Application

DATA_FILE = Path(__file__).resolve().parent / 'data' / 'user_accounts.json'

if __name__ == '__main__':
    run(Application(DATA_FILE).web, host='localhost', port=8080)
