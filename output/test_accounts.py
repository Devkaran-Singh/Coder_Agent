We need to output only the final code, no markdown.

import datetime

import pytest

from accounts import (
    Account,
    AccountError,
    InsufficientFundsError,
    InsufficientSharesError,
    InvalidAmountError,
    InvalidQuantityError,
    UnknownSymbolError,
    TransactionType,
)


def test_initial_deposit():
    acc = Account(user_id="user1", initial_deposit=1000.0)
    assert acc.get_cash_balance() == 1000.0
    assert acc._total_deposits == 1000.0  # internal check for profit/loss
    txs = acc.list_transactions()
    assert len(txs) == 1
    tx = txs[0]
    assert tx.type == TransactionType.DEPOSIT
    assert tx.amount == 1000.0


def test_initial_deposit_negative_raises():
    with pytest.raises(InvalidAmountError):
        Account(user_id="user2", initial_deposit=-10.0)


def test_deposit_and_withdraw():
    acc = Account(user_id="user3")
    acc.deposit(500.0)
    assert acc.get_cash_balance() == 500.0
    assert len(acc.list_transactions()) == 1
    assert acc.list_transactions()[0].type == TransactionType.DEPOSIT

    acc.withdraw(200.0)
    assert acc.get_cash_balance() == 300.0
    txs = acc.list_transactions()
    assert len(txs) == 2
    assert txs[1].type == TransactionType.WITHDRAWAL
    assert txs[1].amount == 200.0


def test_deposit_invalid_amount():
    acc = Account(user_id="user4")
    with pytest.raises(InvalidAmountError):
        acc.deposit(0)
    with pytest.raises(InvalidAmountError):
        acc.deposit(-5)


def test_withdraw_invalid_and_insufficient():
    acc = Account(user_id="user5", initial_deposit=100.0)
    with pytest.raises(InvalidAmountError):
        acc.withdraw(0)
    with pytest.raises(InvalidAmountError):
        acc.withdraw(-10)

    with pytest.raises(InsufficientFundsError):
        acc.withdraw(200.0)


def test_buy_success():
    acc = Account(user_id="buyer", initial_deposit=20000.0)
    acc.buy("AAPL", 10)  # price 150, cost 1500
    assert acc.get_cash_balance() == 20000.0 - 1500.0
    holdings = acc.get_holdings()
    assert holdings == {"AAPL": 10}
    tx = acc.list_transactions()[-1]
    assert tx.type == TransactionType.BUY
    assert tx.symbol == "AAPL"
    assert tx.quantity == 10
    assert tx.price_per_share == 150.0
    assert tx.amount == 1500.0


def test_buy_invalid_quantity():
    acc = Account(user_id="buyer2", initial_deposit=1000.0)
    with pytest.raises(InvalidQuantityError):
        acc.buy("TSLA", 0)
    with pytest.raises(InvalidQuantityError):
        acc.buy("TSLA", -3)


def test_buy_insufficient_funds():
    acc = Account(user_id="buyer3", initial_deposit=1000.0)
    # TSLA price 700, need 2 shares = 1400 > 1000
    with pytest.raises(InsufficientFundsError):
        acc.buy("TSLA", 2)


def test_buy_unknown_symbol():
    acc = Account(user_id="buyer4", initial_deposit=5000.0)
    with pytest.raises(UnknownSymbolError):
        acc.buy("UNKNOWN", 1)


def test_sell_success():
    acc = Account(user_id="seller", initial_deposit=5000.0)
    acc.buy("GOOGL", 1)  # cost 2800
    cash_before_sell = acc.get_cash_balance()
    acc.sell("GOOGL", 1)  # proceeds 2800
    assert acc.get_cash_balance() == cash_before_sell + 2800.0
    assert acc.get_holdings() == {}
    tx = acc.list_transactions()[-1]
    assert tx.type == TransactionType.SELL
    assert tx.symbol == "GOOGL"
    assert tx.quantity == 1
    assert tx.price_per_share == 2800.0
    assert tx.amount == 2800.0


def test_sell_invalid_quantity():
    acc = Account(user_id="seller2", initial_deposit=5000.0)
    acc.buy("AAPL", 5)
    with pytest.raises(InvalidQuantityError):
        acc.sell("AAPL", 0)
    with pytest.raises(InvalidQuantityError):
        acc.sell("AAPL", -2)


def test_sell_insufficient_shares():
    acc = Account(user_id="seller3", initial_deposit=5000.0)
    acc.buy("AAPL", 3)
    with pytest.raises(InsufficientSharesError):
        acc.sell("AAPL", 5)


def test_sell_unknown_symbol():
    acc = Account(user_id="seller4", initial_deposit=5000.0)
    # Add holdings manually to bypass price check on buy
    acc._holdings["UNKNOWN"] = 10
    with pytest.raises(UnknownSymbolError):
        acc.sell("UNKNOWN", 1)


def test_portfolio_and_profit_loss():
    acc = Account(user_id="investor", initial_deposit=10000.0)
    acc.buy("AAPL", 10)   # -1500
    acc.buy("TSLA", 5)    # -3500
    # Cash left = 10000 - 1500 - 3500 = 5000
    assert acc.get_cash_balance() == pytest.approx(5000.0)

    # Holdings value = 10*150 + 5*700 = 1500 + 3500 = 5000
    assert acc.get_portfolio_value() == pytest.approx(10000.0)

    # No profit/loss yet
    assert acc.get_profit_loss() == pytest.approx(0.0)

    # Simulate price change by providing custom price provider
    def mock_price(symbol):
        return {"AAPL": 200.0, "TSLA": 800.0}[symbol]

    acc._price_provider = mock_price
    # New holdings value = 10*200 + 5*800 = 2000 + 4000 = 6000
    assert acc.get_portfolio_value() == pytest.approx(5000.0 + 6000.0)
    assert acc.get_profit_loss() == pytest.approx(11000.0 - 10000.0)


def test_transaction_history_filtering():
    acc = Account(user_id="filter", initial_deposit=1000.0)
    acc.deposit(500.0)   # t1
    acc.withdraw(200.0)  # t2
    acc.buy("AAPL", 2)   # t3

    all_txs = acc.list_transactions()
    assert len(all_txs) == 4  # initial deposit + 3 actions

    # Capture timestamps
    t1_ts = all_txs[1].timestamp
    t2_ts = all_txs[2].timestamp
    t3_ts = all_txs[3].timestamp

    # Filter from after t1
    filtered = acc.get_transaction_history(start=t2_ts)
    assert len(filtered) == 3
    assert all(tx.timestamp >= t2_ts for tx in filtered)

    # Filter up to t2
    filtered2 = acc.get_transaction_history(end=t2_ts)
    assert len(filtered2) == 3  # includes initial deposit, deposit, withdrawal
    assert all(tx.timestamp <= t2_ts for tx in filtered2)

    # Filter between t1 and t3
    between = acc.get_transaction_history(start=t1_ts, end=t3_ts)
    assert len(between) == 4  # all transactions fall in range inclusive
    assert between[0].timestamp == all_txs[0].timestamp  # initial deposit
    assert between[-1].timestamp == all_txs[3].timestamp
