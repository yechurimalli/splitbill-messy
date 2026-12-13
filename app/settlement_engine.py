from decimal import Decimal

from app.currency_utils import as_money


def _paise(value):
    return int(Decimal(value) * 100)


def _shares(amount, participants):
    total_paise = _paise(amount)
    if total_paise % 100 == 0:
        base_rupees, remainder = divmod(total_paise // 100, len(participants))
        return [
            base_rupees * 100 + (100 if index < remainder else 0)
            for index in range(len(participants))
        ]
    base_paise, remainder = divmod(total_paise, len(participants))
    return [base_paise + (1 if index < remainder else 0) for index in range(len(participants))]


def balances_for(expenses, members):
    balances = {member: 0 for member in members}
    for expense in expenses:
        participants = expense["participants"] or list(members)
        amount_paise = _paise(expense["amount"])
        balances[expense["payer"]] += amount_paise
        for person, share_paise in zip(participants, _shares(expense["amount"], participants)):
            balances[person] -= share_paise
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = [(-balances[name], name) for name in members if balances[name] < 0]
    creditors = [(balances[name], name) for name in members if balances[name] > 0]
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        rendered = as_money(f"{Decimal(paid) / Decimal(100):.2f}")
        transfers.append({"from": debtor, "to": creditor, "amount": rendered})
        owed -= paid
        due -= paid
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed <= 0:
            i += 1
        if due <= 0:
            j += 1
    return transfers
