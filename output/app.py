import datetime
import gradio as gr
from typing import Optional

# Import the backend Account class and related exceptions
from accounts import (
    Account,
    AccountError,
    InsufficientFundsError,
    InsufficientSharesError,
    InvalidAmountError,
    InvalidQuantityError,
    UnknownSymbolError,
)

# Global account instance (single user demo)
account: Optional[Account] = None

# ----------------------------------------------------------------------
# Helper functions for UI
# ----------------------------------------------------------------------
def _ensure_account():
    if account is None:
        raise AccountError("Account has not been created yet.")
    return account

def create_account(initial_deposit: float):
    global account
    if account is not None:
        return "Account already exists."
    try:
        account = Account(user_id="demo_user", initial_deposit=initial_deposit)
        return f"Account created with initial deposit ${initial_deposit:.2f}."
    except AccountError as e:
        return f"Error creating account: {e}"

def deposit_funds(amount: float):
    try:
        acc = _ensure_account()
        acc.deposit(amount)
        return f"Deposited ${amount:.2f}. New cash balance: ${acc.get_cash_balance():.2f}"
    except AccountError as e:
        return f"Deposit failed: {e}"

def withdraw_funds(amount: float):
    try:
        acc = _ensure_account()
        acc.withdraw(amount)
        return f"Withdrew ${amount:.2f}. New cash balance: ${acc.get_cash_balance():.2f}"
    except AccountError as e:
        return f"Withdrawal failed: {e}"

def trade(symbol: str, qty: int, trade_type: str):
    try:
        acc = _ensure_account()
        if trade_type == "Buy":
            acc.buy(symbol, qty)
            action = "bought"
        else:
            acc.sell(symbol, qty)
            action = "sold"
        return f"Successfully {action} {qty} shares of {symbol.upper()}."
    except AccountError as e:
        return f"Trade failed: {e}"

def get_summary():
    try:
        acc = _ensure_account()
        cash = acc.get_cash_balance()
        holdings = acc.get_holdings()
        portfolio_value = acc.get_portfolio_value()
        profit_loss = acc.get_profit_loss()
        # Build markdown table for holdings
        holdings_md = "Symbol | Quantity\n--- | ---\n"
        if holdings:
            for sym, q in holdings.items():
                holdings_md += f"{sym} | {q}\n"
        else:
            holdings_md += "None | 0\n"
        md = (
            f"**Cash Balance:** ${cash:.2f}\n\n"
            f"**Portfolio Value:** ${portfolio_value:.2f}\n\n"
            f"**Profit / Loss:** ${profit_loss:.2f}\n\n"
            f"**Holdings:**\n\n{holdings_md}"
        )
        return md
    except AccountError as e:
        return f"Error: {e}"

def get_transactions():
    try:
        acc = _ensure_account()
        lines = []
        for tx in acc.list_transactions():
            ts = tx.timestamp.strftime("%Y-%m-%d %H:%M:%S")
            if tx.type.name in ("DEPOSIT", "WITHDRAWAL"):
                lines.append(f"{ts} | {tx.type.value} | ${tx.amount:.2f}")
            else:
                lines.append(
                    f"{ts} | {tx.type.value} | {tx.quantity} {tx.symbol} @ ${tx.price_per_share:.2f} = ${tx.amount:.2f}"
                )
        if not lines:
            return "No transactions yet."
        header = "Timestamp | Type | Details\n--- | --- | ---\n"
        return header + "\n".join(lines)
    except AccountError as e:
        return f"Error: {e}"

# ----------------------------------------------------------------------
# Gradio UI definition
# ----------------------------------------------------------------------
with gr.Blocks(title="Trading Simulation Demo") as demo:
    gr.Markdown("# Simple Trading Simulation Demo")
    with gr.Tabs():
        with gr.TabItem("Account"):
            with gr.Row():
                init_dep = gr.Number(label="Initial deposit", value=0.0, precision=2)
                create_btn = gr.Button("Create Account")
            create_out = gr.Textbox(label="Status", interactive=False)

            with gr.Row():
                dep_amount = gr.Number(label="Deposit amount", value=0.0, precision=2)
                dep_btn = gr.Button("Deposit")
            dep_out = gr.Textbox(label="Result", interactive=False)

            with gr.Row():
                wit_amount = gr.Number(label="Withdraw amount", value=0.0, precision=2)
                wit_btn = gr.Button("Withdraw")
            wit_out = gr.Textbox(label="Result", interactive=False)

            create_btn.click(fn=create_account, inputs=init_dep, outputs=create_out)
            dep_btn.click(fn=deposit_funds, inputs=dep_amount, outputs=dep_out)
            wit_btn.click(fn=withdraw_funds, inputs=wit_amount, outputs=wit_out)

        with gr.TabItem("Trade"):
            with gr.Row():
                trade_symbol = gr.Dropdown(
                    label="Symbol",
                    choices=["AAPL", "TSLA", "GOOGL"],
                    value="AAPL",
                    )
                trade_qty = gr.Number(label="Quantity", value=1, precision=0)
                trade_type = gr.Radio(label="Action", choices=["Buy", "Sell"], value="Buy")
                trade_btn = gr.Button("Execute")
            trade_out = gr.Textbox(label="Result", interactive=False)

            trade_btn.click(
                fn=trade,
                inputs=[trade_symbol, trade_qty, trade_type],
                outputs=trade_out,
            )

        with gr.TabItem("Overview"):
            refresh_btn = gr.Button("Refresh Summary")
            summary_md = gr.Markdown()

            refresh_btn.click(fn=get_summary, inputs=None, outputs=summary_md)

        with gr.TabItem("Transactions"):
            refresh_tx_btn = gr.Button("Refresh Transactions")
            tx_md = gr.Markdown()

            refresh_tx_btn.click(fn=get_transactions, inputs=None, outputs=tx_md)

if __name__ == "__main__":
    demo.launch()