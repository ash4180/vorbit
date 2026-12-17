# Test data

Read in Step 2.

## Where data may be made

1. The local app and DEV can be changed freely. A missing record is made, not reported as missing.
2. Any other environment (staging, production, unknown): create, change and delete nothing. A check that needs a record there is `Not done`, cause `data`.

## How

1. Name every record `QA <YYYY-MM-DD> <what>`, so teammates can tell it is test data.
2. Use the project's own API or test helpers (seed scripts, fixtures). The app's screens are fine too. Never write to the database directly.
3. Each flow test makes its own records, in its own setup, before its recording starts. Then checks can run at the same time. Use the recorded screens only when making the record is the thing being tested.
4. Make the starting state the plan names: for a list, enough rows to cross a page, with repeated values in the sorted column.
5. No log and no clean-up are needed on the local app or DEV.

## Never

1. Never change or delete a record this run did not make. To act on a shared record, make your own copy and act on that.
2. Never make a record that sends a message (a page, an alert, an email, an SMS, a chat post) to a real person. Use test accounts as the only receivers. When that is not possible, the check is `Not done`, cause `person`.
3. Data no test account can make (billing, a real device, an outside service) is `Not done`, cause `data`, with what is needed.
