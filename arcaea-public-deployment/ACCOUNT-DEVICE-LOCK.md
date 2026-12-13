# Account Device-Lock Recovery

Arcaea-server stores every successful login in the `login` table. Upstream
defaults allow one device and automatically ban accounts when the limit is
exceeded. Reinstalling the patched client changes its install ID, so the old
and new install IDs can incorrectly lock an account.

## Permanent policy

Run once on `bm`:

```bash
cd /srv/arcaea-public
bash scripts/configure-login-policy.sh
```

This sets:

```text
LOGIN_DEVICE_NUMBER_LIMIT = 5
ALLOW_LOGIN_SAME_DEVICE = True
ALLOW_BAN_MULTIDEVICE_USER_AUTO = False
```

It backs up `config/config.py`, restarts Arcaea, and does not delete account
or score data.

## Unlock existing accounts

Use usernames, not passwords:

```bash
cd /srv/arcaea-public
bash scripts/reset-login-lock.sh BantM other_username
```

The script backs up all server databases, deletes the users' `login` rows,
and clears `ban_flag`. It does not require the user's phone, ADB, USB, or a
wireless-debugging connection.
