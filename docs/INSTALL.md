# Installation on an existing development realm

## Prerequisites

Use a private 64-bit Ubuntu 24.04 host with Python 3.12, MariaDB 10.11, local Unix sockets and a working TBC realm with ID 1. All three game schemas must be on that same instance. Both game listeners must be reachable on loopback for status checks. Test with disposable data. Back up the entire instance including grants and routines before installing. The site creates its own schema and logins. Registration and password changes write to native authentication.

Test versions were MariaDB 10.11.14, Python 3.12.3, Ubuntu python3-pymysql 1.0.2-2ubuntu1.1, python3-gunicorn 20.1.0-6ubuntu0.1 and Caddy 2.11.9. Obtain dependencies through approved packages. No third-party executables are bundled. The Caddy binary must be on PATH. Do not start a second public HTTP service or replace any existing Caddy configuration. The preview runs a foreground Caddy process with its admin endpoint and automatic HTTPS disabled.

On a matching Ubuntu installation a system administrator can install missing packages with the following command. Obtain the standalone Caddy binary separately from https://caddyserver.com/ if required and verify its published digest.

```sh
sudo apt install python3 python3-pymysql python3-gunicorn python3-packaging python3-setuptools mariadb-client openssl curl tzdata
python3 -B -c 'import pymysql,gunicorn,sqlite3,tomllib'
caddy version
```

## Prepare

Run from the extracted source root as an unprivileged local developer. Use an absolute source path without spaces. The runtime must be new, outside this source tree, inaccessible to other users and short enough for a Unix socket. Use one profile per site and per MariaDB instance.

```sh
umask 077
python3 -B tools/verify.py
R="$HOME/fernweh-run"
cp -n example.toml "$HOME/fernweh-preview.toml"
```

Edit the copied TOML. Select `implementation = "one"` or `"cmangos"`. Set the actual auth, characters and world schema names, MariaDB socket, local authentication and world ports, and the game DNS name displayed to players. The sample uses realmd, characters and mangos as schema names. For ONE, use your own existing names. The preview reserves the website name fernweh.test and local TCP 19443. Verify that port is free.

```sh
python3 -B manage.py prepare "$HOME/fernweh-preview.toml" "$R"
```

This step generates private SQL, portal credentials, a one-year self-signed TLS leaf, site.toml, realm.toml and the Caddy configuration. It makes no database connection. Keep the runtime private. Never send install.sql, portal.key, server.key, browser data, logs or backups with a release.

## Install the portal

Review [DATABASE.md](DATABASE.md). The examples use the local DBA socket login. Set SOCK to the same reviewed value as the TOML. Validate the destination in the first command. Run commands separately and stop at the first failure. The shell reads the private SQL as the developer before sudo starts the client. Do not enable forced continuation.

```sh
SOCK=/run/mysqld/mysqld.sock
sudo mariadb --no-defaults --protocol=socket --socket="$SOCK" -e 'SELECT @@datadir,@@version; SHOW DATABASES;'
sudo mariadb --no-defaults --protocol=socket --socket="$SOCK" < "$R/check.sql"
sudo mariadb --no-defaults --protocol=socket --socket="$SOCK" < "$R/install.sql"
python3 -B manage.py init "$R"
python3 -B manage.py verify "$R"
```

The check-only script tests game columns, realm presence and collisions. The installer repeats it before DDL. MariaDB DDL is not transactional. If installation fails midway, preserve the first error privately, stop and follow the rollback guide. Do not rerun against a partially installed database. Optional offline readers have a separate script.

## Assign website ownership

Use an existing ordinary, unbanned synthetic game account you control. Create it via the realm console first if needed. Do not give it GM privileges. In the local DBA console substitute your approved schema and account name in this narrow lookup.

```sql
SELECT id,UPPER(username),DATE(joindate) FROM realmd.account
WHERE username='YOURTESTNAME' AND gmlevel=0;
```

With the site stopped, edit the [realm] section of the generated site.toml. Set owner_id to the returned integer, owner_name to the quoted uppercase name, and owner_date to the quoted YYYY-MM-DD date. Leave the three fields at their initial values for no owner. Run verify again and confirm the owner status. An owner needs all three values and a valid session. To revoke ownership stop Gunicorn, reset the ID to zero and both strings to empty, then restart. Recheck before reusing any account ID. Website ownership grants no realm console privileges.

For a registration demonstration set registration=true in the generated [site] section before startup. Existing Foundry settings take precedence over these defaults. Keep external mail off. Password recovery by external mail is unavailable. Leave the courier stopped.

## Start and connect

From the same source directory in two private terminals, run one command per terminal.

```sh
python3 -B manage.py serve "$HOME/fernweh-run"
python3 -B manage.py https "$HOME/fernweh-run"
```

Verify locally without suppressing certificate checks.

```sh
curl -fsS --noproxy '*' --cacert "$HOME/fernweh-run/server.crt" --connect-to fernweh.test:443:127.0.0.1:19443 https://fernweh.test/realmstatus/live/
openssl x509 -in "$HOME/fernweh-run/server.crt" -noout -fingerprint -sha256
```

For a separate browser workstation, replace user and devhost with the authorized SSH endpoint. Use a free local port 443. Binding that port may require local privileges on Unix. Keep the forwarding process running.

```sh
scp user@devhost:fernweh-run/server.crt .
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:443:127.0.0.1:19443 user@devhost
```

Map fernweh.test to 127.0.0.1 in the workstation hosts file after checking existing entries. Compare the leaf fingerprint with the trusted server console, then trust the exact certificate only in the test user or browser profile. Browse https://fernweh.test/ and use /login/ and /administration/. Never copy the private key. Keep the canonical origin on 443 for secure session cookies and origin checks. This tunnel carries the website only. Retain the existing realm's normal game access.
