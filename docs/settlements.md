# Settlements: Schedule and Statuses

> Fictional sample documentation for a demo project. Not real policy of any company.

## Settlement schedule
Card sales are settled to your bank account **one business day (T+1)** after the batch is closed. Batches closed after the **22:00 cutoff** are treated as next-day batches. Weekends and bank holidays are not business days.

## Settlement statuses
- **pending:** the batch was received and is being processed.
- **paid:** the money was sent to your bank account. Allow up to 4 hours for it to appear.
- **on_hold:** part or all of the amount is held, usually because of an open chargeback or a risk review.
- **failed:** the bank rejected the transfer, usually because the account details are wrong or the account is closed.

## What to do if a settlement failed
Update your bank account details in the merchant portal. Failed settlements are retried automatically 2 business days after the details are updated.

## Settlement reports
Daily settlement reports are available in the merchant portal under Reports > Settlements, in CSV and PDF.
