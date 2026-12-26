# Micro Banking System

Sistema bancário web simples: cadastre-se, movimente o saldo e transfira para outras contas.
Projeto de estudo, sem dinheiro real.

## Funcionalidades

- Cadastro (a partir de 18 anos), login e logout
- Depósito, saque e transferência entre contas
- Edição de perfil, troca de senha e exclusão da conta

## Tecnologias

Python 3.11+, [Bottle](https://bottlepy.org), HTML, CSS e JavaScript puros. Os dados ficam em um arquivo JSON local.

## Como rodar

```bash
git clone https://github.com/Solisfeeld/micro_banking_system.git
cd micro_banking_system
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Acesse <http://localhost:8080> e crie uma conta. Os dados são gravados em `data/`, fora do Git.

## Testes

```bash
python -m unittest
```

## Estrutura

```
main.py             inicia o servidor
app/
  controllers/      rotas HTTP e sessões
  models/           contas, regras bancárias e persistência
  views/            páginas HTML
  static/           CSS, JavaScript e imagens
  money.py          valores em centavos
  passwords.py      hash de senhas
  validators.py     validação de cadastro
docs/               diagrama de classes
tests/              testes automatizados
```

## Exemplo de uso

As operações recebem e devolvem JSON e exigem uma sessão ativa (cookie criado no login):

```http
POST /transferencia
Content-Type: application/json

{"destinationAccount": "123ABC", "amount": "25.50"}
```

```json
{"success": true, "message": "Transferência realizada com sucesso.", "new_balance": "74.50"}
```

| Rota | Campos |
| --- | --- |
| `POST /deposito` | `amount` |
| `POST /saque` | `amount` |
| `POST /transferencia` | `destinationAccount`, `amount` |

Erros retornam `{"success": false, "message": "..."}` com o código adequado: `400` dados inválidos,
`401` sem sessão, `404` conta inexistente e `409` saldo insuficiente.

## Boas práticas adotadas

- Saldos em centavos inteiros, sem erros de ponto flutuante
- Transferências atômicas: as duas contas são gravadas juntas, ou nenhuma
- Senhas com hash `scrypt`; sessões individuais que expiram em 1 hora
