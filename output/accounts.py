from collections import defaultdict
from dataclasses import dataclass
import datetime
from enum import Enum
from typing import Dict, List, Optional, Callable


class AccountError(RuntimeError):
    """Base class for all account-related errors."""


class InsufficientFundsError(AccountError):
    """Raised when a cash operation would result in a negative balance."""


class InsufficientSharesError(AccountError):
    """Raised when attempting to sell more shares than are owned."""


class InvalidQuantityError(AccountError):
    """Raised when a share quantity is not a positive integer."""


class InvalidAmountError(AccountError):
    """Raised when a cash amount is not a positive number."""


class UnknownSymbolError(AccountError):
    """Raised when a ticker symbol is not recognised by the price provider."""


class TransactionType(Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    BUY = "buy"
    SELL = "sell"


@dataclass(frozen=True)
class Transaction:
    timestamp: datetime.datetime          # UTC time of the event
    type: TransactionType                 # DEPOSIT / WITHDRAWAL / BUY / SELL
    amount: float = 0.0                   # cash moved (for deposit/withdrawal)
    symbol: str = ""                      # ticker (for BUY/SELL)
    quantity: int = 0                     # shares (for BUY/SELL)
    price_per_share: float = 0.0          # price used at execution time (for BUY/SELL)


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
    price_map = {
        "AAPL": 150.0,
        "TSLA": 700.0,
        "GOOGL": 2800.0,
    }
    try:
        return price_map[symbol.upper()]
    except KeyError:
        raise UnknownSymbolError(f"Symbol '{symbol}' is not supported.") from None


class Account:
    """
    Core object representing a single user's trading simulation account.
    """

    def __init__(
        self,
        user_id: str,
        initial_deposit: float = 0.0,
        price_provider: Callable[[str], float] = get_share_price,
    ) -> None:
        if initial_deposit < 0:
            raise InvalidAmountError("Initial deposit cannot be negative.")
        self._user_id: str = user_id
        self._cash_balance: float = float(initial_deposit)
        self._total_deposits: float = float(initial_deposit)
        self._holdings: defaultdict[str, int] = defaultdict(int)
        self._transactions: List[Transaction] = []
        self._price_provider = price_provider

        if initial_deposit > 0:
            self._record_transaction(
                TransactionType.DEPOSIT,
                amount=initial_deposit,
            )

    # -----------------------------------------------------------------
    # Public API
    # -----------------------------------------------------------------
    def deposit(self, amount: float) -> None:
        if amount <= 0:
            raise InvalidAmountError("Deposit amount must be positive.")
        self._cash_balance += amount
        self._total_deposits += amount
        self._record_transaction(TransactionType.DEPOSIT, amount=amount)

    def withdraw(self, amount: float) -> None:
        if amount <= 0:
            raise InvalidAmountError("Withdrawal amount must be positive.")
        if self._cash_balance - amount < -1e-9:
            raise InsufficientFundsError("Insufficient cash for withdrawal.")
        self._cash_balance -= amount
        self._record_transaction(TransactionType.WITHDRAWAL, amount=amount)

    def buy(self, symbol: str, quantity: int) -> None:
        if quantity <= 0:
            raise InvalidQuantityError("Buy quantity must be a positive integer.")
        price = self._price_provider(symbol)
        total_cost = price * quantity
        if self._cash_balance - total_cost < -1e-9:
            raise InsufficientFundsError("Insufficient cash to buy shares.")
        self._cash_balance -= total_cost
        self._holdings[symbol.upper()] += quantity
        self._record_transaction(
            TransactionType.BUY,
            amount=total_cost,
            symbol=symbol.upper(),
            quantity=quantity,
            price_per_share=price,
        )

    def sell(self, symbol: str, quantity: int) -> None:
        if quantity <= 0:
            raise InvalidQuantityError("Sell quantity must be a positive integer.")
        sym = symbol.upper()
        if self._holdings.get(sym, 0) < quantity:
            raise InsufficientSharesError(
                f"Not enough shares of {sym} to sell (owned: {self._holdings.get(sym,0)})."
            )
        price = self._price_provider(sym)
        proceeds = price * quantity
        self._cash_balance += proceeds
        new_qty = self._holdings[sym] - quantity
        if new_qty:
            self._holdings[sym] = new_qty
        else:
            del self._holdings[sym]
        self._record_transaction(
            TransactionType.SELL,
            amount=proceeds,
            symbol=sym,
            quantity=quantity,
            price_per_share=price,
        )

    def get_cash_balance(self) -> float:
        return self._cash_balance

    def get_holdings(self) -> Dict[str, int]:
        # Return a copy without zero‑quantity entries.
        return {sym: qty for sym, qty in self._holdings.items() if qty != 0}

    def get_portfolio_value(self) -> float:
        holdings_value = sum(
            self._price_provider(sym) * qty for sym, qty in self._holdings.items()
        )
        return self._cash_balance + holdings_value

    def get_profit_loss(self) -> float:
        return self.get_portfolio_value() - self._total_deposits

    def list_transactions(self) -> List[Transaction]:
        return list(self._transactions)

    def get_transaction_history(
        self,
        start: Optional[datetime.datetime] = None,
        end: Optional[datetime.datetime] = None,
    ) -> List[Transaction]:
        filtered = []
        for tx in self._transactions:
            if start and tx.timestamp < start:
                continue
            if end and tx.timestamp > end:
                continue
            filtered.append(tx)
        return filtered

    # -----------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------
    def _record_transaction(
        self,
        tx_type: TransactionType,
        amount: float = 0.0,
        symbol: str = "",
        quantity: int = 0,
        price_per_share: float = 0.0,
    ) -> None:
        tx = Transaction(
            timestamp=datetime.datetime.utcnow(),
            type=tx_type,
            amount=amount,
            symbol=symbol,
            quantity=quantity,
            price_per_share=price_per_share,
        )
        self._transactions.append(tx)