**

## `accounts.py` – Design Overview  

The module implements a single public class **`Account`** that represents a user’s trading simulation account.  
All supporting types (transactions, enums, helpers) are defined inside the same module so the file is completely self‑contained and ready for unit testing or UI integration.

---

### Table of Contents
1. [Public API](#public-api)  
2. [Internal Data Structures](#internal-data-structures)  
3. [Exception Hierarchy](#exception-hierarchy)  
4. [Helper: `get_share_price`](#helper-get_share_price)  
5. [Method‑by‑Method Specification](#method-by-method-specification)  

---  

## 1. Public API  

| Symbol | Type | Description |
|--------|------|-------------|
| `class Account` | class | Core object representing a single user’s account. |
| `Account.__init__(self, user_id: str, initial_deposit: float = 0.0)` | ctor | Create a new account with an optional initial cash deposit. |
| `Account.deposit(self, amount: float) -> None` | method | Add cash to the account. |
| `Account.withdraw(self, amount: float) -> None` | method | Remove cash, enforcing non‑negative balance. |
| `Account.buy(self, symbol: str, quantity: int) -> None` | method | Record a purchase, checking available cash. |
| `Account.sell(self, symbol: str, quantity: int) -> None` | method | Record a sale, checking share ownership. |
| `Account.get_cash_balance(self) -> float` | method | Current liquid cash. |
| `Account.get_holdings(self) -> Dict[str, int]` | method | Mapping of ticker → share count (only symbols with non‑zero qty). |
| `Account.get_portfolio_value(self) -> float` | method | Cash + market value of all holdings (uses `get_share_price`). |
| `Account.get_profit_loss(self) -> float` | method | (`portfolio_value` – `total_deposits`). |
| `Account.list_transactions(self) -> List[Transaction]` | method | Chronological list of every deposit, withdrawal, buy, sell. |
| `Account.get_transaction_history(self, start: datetime = None, end: datetime = None) -> List[Transaction]` | method | Optional date‑range filter. |

> **Note:** All monetary values are **float** (representing USD). All quantities are **int** (whole shares).  

---

## 2. Internal Data Structures  

### 2.1 `TransactionType` (Enum)
```python
class TransactionType(Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    BUY = "buy"
    SELL = "sell"
```

### 2.2 `Transaction` (dataclass)
```python
@dataclass(frozen=True)
class Transaction:
    timestamp: datetime          # UTC time of the event
    type: TransactionType        # DEPOSIT / WITHDRAWAL / BUY / SELL
    amount: float = 0.0          # cash moved (for deposit/withdrawal)
    symbol: str = ""             # ticker (for BUY/SELL)
    quantity: int = 0            # shares (for BUY/SELL)
    price_per_share: float = 0.0 # price used at execution time (for BUY/SELL)
```
*The `price_per_share` is captured at transaction time using `get_share_price(symbol)` so profit/loss can be computed historically if needed.*

### 2.3 Account State Variables (private)
| Variable | Type | Role |
|----------|------|------|
| `_user_id` | `str` | Identifier for the owner (unused by logic but useful for UI). |
| `_cash_balance` | `float` | Current liquid cash. |
| `_holdings` | `defaultdict[str, int]` | Symbol → net share count (may be negative only if error, never allowed). |
| `_transactions` | `List[Transaction]` | Append‑only log of every operation. |
| `_total_deposits` | `float` | Cumulative sum of all successful deposits (used for profit/loss). |

---

## 3. Exception Hierarchy  

All domain‑specific errors inherit from `AccountError` for easy catching.

```python
class AccountError(RuntimeError): ...
class InsufficientFundsError(AccountError): ...
class InsufficientSharesError(AccountError): ...
class InvalidQuantityError(AccountError): ...
class InvalidAmountError(AccountError): ...
class UnknownSymbolError(AccountError): ...
```

*Each exception carries a descriptive message; the module never raises generic `Exception`.*

---

## 4. Helper: `get_share_price(symbol)`  

A **module‑level** function (provided by the platform) that returns the **current market price** for a ticker.  

```python
def get_share_price(symbol: str) -> float:
    """
    Return the latest price for `symbol`.
    Test implementation (hard‑coded):
        "AAPL"  -> 150.0
        "TSLA"  -> 700.0
        "GOOGL" -> 2800.0
    Raises:
        UnknownSymbolError if the symbol is not supported.
    """
```

The `Account` class calls this function **exactly once** per buy/sell transaction to lock in the execution price.

---

## 5. Method‑by‑Method Specification  

Below each public method is described with:

* **Signature** (including type hints)  
* **Purpose**  
* **Pre‑conditions / validation**  
* **Side‑effects** (state changes, transaction log)  
* **Exceptions raised**  

### 5.1 Constructor  

```python
def __init__(self, user_id: str, initial_deposit: float = 0.0) -> None
```
* Validates `initial_deposit >= 0`.  
* Sets `_cash_balance = initial_deposit`.  
* `_total_deposits` starts as `initial_deposit`.  
* If `initial_deposit > 0`, records a **DEPOSIT** transaction at construction time.  

### 5.2 `deposit`  

```python
def deposit(self, amount: float) -> None
```
* Validate `amount > 0`, else raise `InvalidAmountError`.  
* Increment `_cash_balance` by `amount`.  
* Increment `_total_deposits` by same amount.  
* Append a **DEPOSIT** transaction with `amount` set, other fields empty.  

### 5.3 `withdraw`  

```python
def withdraw(self, amount: float) -> None
```
* Validate `amount > 0`.  
* Ensure `_cash_balance - amount >= 0`; otherwise raise `InsufficientFundsError`.  
* Decrement `_cash_balance`.  
* Append a **WITHDRAWAL** transaction.  

### 5.4 `buy`  

```python
def buy(self, symbol: str, quantity: int) -> None
```
* Validate `quantity > 0`.  
* Resolve `price = get_share_price(symbol)` – may raise `UnknownSymbolError`.  
* Compute `total_cost = price * quantity`.  
* Verify `_cash_balance >= total_cost`; else raise `InsufficientFundsError`.  
* Decrement `_cash_balance` by `total_cost`.  
* Increment `_holdings[symbol]` by `quantity`.  
* Append a **BUY** transaction capturing `amount=total_cost`, `price_per_share=price`.  

### 5.5 `sell`  

```python
def sell(self, symbol: str, quantity: int) -> None
```
* Validate `quantity > 0`.  
* Ensure `_holdings.get(symbol, 0) >= quantity`; else raise `InsufficientSharesError`.  
* Resolve `price = get_share_price(symbol)`.  
* Compute `proceeds = price * quantity`.  
* Increment `_cash_balance` by `proceeds`.  
* Decrement `_holdings[symbol]` by `quantity` (remove entry if count reaches zero).  
* Append a **SELL** transaction with `amount=proceeds`, `price_per_share=price`.  

### 5.6 `get_cash_balance`  

```python
def get_cash_balance(self) -> float
```
* Returns the current liquid cash (no side‑effects).  

### 5.7 `get_holdings`  

```python
def get_holdings(self) -> Dict[str, int]
```
* Returns a **new dict** filtering out zero‑share symbols, preserving immutability for callers.  

### 5.8 `get_portfolio_value`  

```python
def get_portfolio_value(self) -> float
```
* Computes `cash = _cash_balance`.  
* For each `(symbol, qty)` in `_holdings`, fetch `price = get_share_price(symbol)` and add `price * qty`.  
* Returns `cash + holdings_value`.  

### 5.9 `get_profit_loss`  

```python
def get_profit_loss(self) -> float
```
* `return self.get_portfolio_value() - self._total_deposits`.  
* Positive → profit, negative → loss.  

### 5.10 `list_transactions`  

```python
def list_transactions(self) -> List[Transaction]
```
* Returns a **shallow copy** of the internal transaction list (preserves order).  

### 5.11 `get_transaction_history`  

```python
def get_transaction_history(
    self,
    start: datetime | None = None,
    end: datetime | None = None
) -> List[Transaction]
```
* Filters `_transactions` where `timestamp >= start` (if provided) and `timestamp <= end` (if provided).  
* Returns filtered list in chronological order.  

---

## 6. Extensibility & Testing Hooks  

* **Dependency Injection** – `Account` could accept a custom `price_provider` callable in its constructor (defaulting to module‑level `get_share_price`). This makes unit tests deterministic without monkey‑patching.  
* **Thread‑Safety** – Not required for the simulation, but all state changes are isolated to instance attributes; adding a `threading.Lock` later would be straightforward.  
* **Serialization** – Because all state attributes are JSON‑serializable (`float`, `int`, `dict`, list of simple dataclasses), persisting an account to disk can be added with `json.dumps(account.__dict__)`.  

---

### Example Usage (for the implementer)

```python
from accounts import Account

acct = Account(user_id="alice", initial_deposit=10_000)

acct.buy("AAPL", 20)       # buys at $150 each → $3,000 cash spent
acct.sell("AAPL", 5)       # sells 5 shares at $150 each → $750 cash added

print(acct.get_cash_balance())        # remaining cash
print(acct.get_holdings())            # {'AAPL': 15}
print(acct.get_portfolio_value())     # cash + (15 * 150)
print(acct.get_profit_loss())         # value - 10_000
print(acct.list_transactions())
```

---

**End of Design**. The file `accounts.py` containing the classes, enums, dataclasses, and the `get_share_price` stub can be written directly from this specification.