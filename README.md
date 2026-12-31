# subscription-finder

Find forgotten subscriptions in your bank CSV, offline.

## Use

Needs Python 3.8 or newer. No packages to install.

```
python find_subs.py sample.csv
python find_subs.py export.csv --day-first
```
Needs date, description and amount (or debit) columns. Detects weekly, monthly, quarterly and yearly charges. It can miss irregular ones and can flag regular purchases, so check the list. If your card export shows purchases as positive and payments as negative, remove the minus signs or payments will be read as spending.
