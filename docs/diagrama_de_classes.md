# Diagrama de classes

```mermaid
classDiagram
    Person <|-- UserAccount
    Application *-- Bank
    Application *-- SessionStore
    Bank o-- DataRecord
    DataRecord *-- UserAccount

    class Person {
        +str first_name
        +str last_name
        +str dob
    }
    class UserAccount {
        +str email
        +str password_hash
        +str bank_account_id
        +int balance_cents
    }
    class Application {
        +Bottle web
        +Bank bank
        +SessionStore sessions
    }
    class Bank {
        +register()
        +authenticate()
        +deposit()
        +withdraw()
        +transfer()
        +update_profile()
        +update_password()
        +delete_account()
    }
    class SessionStore {
        +create(account_id)
        +account_id(session_id)
        +revoke(session_id)
        +revoke_account(account_id)
    }
    class DataRecord {
        +get(bank_account_id)
        +find_by_email(email)
        +save(accounts)
        +delete(bank_account_id)
    }
```
