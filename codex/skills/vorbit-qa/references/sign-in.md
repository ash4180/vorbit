# Test accounts and sign-in

Read in Step 1 (to pick accounts) and Step 2 (the pre-check). When a test account "cannot sign in", the cause is most often the method, not the password. Use the project's own way in.

## The accounts are set up ahead

1. A repository has a fixed set of QA accounts, one per role. A test never changes a role or a permission.
2. They live in the env file the project's tests load (for example `.env.local`): one key per account, in the project's own key pattern. The comment line above each key says the role and the permission case it covers.
3. To pick an account, read key names and comment lines only. A value is used in one place: the project's sign-in setup, or a flow test, reads it from the environment to type it. Never print a value, save it, or put it in a file, a message or a recording.
4. Pick each check's account from those comment lines. Write the key name in the check's `Needs:` line. Never use an account from memory, chat history or an old run.
5. A key that is missing in this worktree's env file but present in the main checkout's: name it, and copy that line over.

## A case no account covers

You find this in Step 1, before any test starts.

1. With a `setup` script in `~/.vorbit/qa/<repo>/`: use it to add one new fixed account for that role, and add its key and comment line to the env file. The account stays for next time.
2. With no setup script, or unattended: the check is `Not done`, cause `data`, with the role it needs.
3. Never make a temporary role and undo it after. Never move an existing account to another role.

## Pre-check (Step 2, seconds)

For each account the plan uses:

1. Renew its saved login with the project's own sign-in setup (its auth setup test or global setup). Point it at the same address and port the checks use: a saved login works only at the address where it was made.
2. Open the app in a new, clean browser context with that saved login.
3. Confirm two things from what the app shows: the signed-in user is the expected one, and the role still has the expected permissions.
4. A mismatch on DEV, with a `setup` script: write down the role the account has now, run the script to put the account back, sign in again, and say so in one line of the result. Without the script: that account's checks are `Not done`, cause `environment`.

## During the run

1. One browser context per account. Never sign in as a second account where another one was signed in: the old login can win.
2. Sign in before a check's recording starts. A typed password never appears in a recording, a log, a message or the result.
3. Flow tests use the project's sign-in setup and saved logins. Never write a second sign-in script.
4. When the sign-in screen shows up mid-run: renew that saved login once and start the check again from its first step.
5. Sign-in still fails: that account's checks are `Not done`, cause `environment`. Give the address, the step that failed, and the exact message the app showed.
