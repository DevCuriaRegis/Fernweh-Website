# Install the connected Fernweh portal

## Compatibility and boundaries

Use Ubuntu 24.04, Python 3.12, MariaDB 10.11, Gunicorn, PyMySQL, systemd and Caddy. The target is CMaNGOS-TBC 2.4.3 build 8606 with a single realm per characters schema. The auth schema needs hexadecimal s/v verifiers, account bans and realmcharacters. All four schemas must share one MariaDB instance. TrinityCore, AzerothCore, Classic and Wrath layouts are untested.

A schema-only trial used CMaNGOS-TBC base table definitions from checkout 91bab5234 with synthetic records and MariaDB 10.11. It exercised the migration, portal grants, registration, password matching, dashboard, Armory and status queries. Network reachability was simulated. This was not a complete fresh host deployment or a live SMTP or game-client test.

Back up your databases and test in a private installation first. The Armory publishes non-deleted characters outside the configured bot prefix, including staff, with public guild, gear and arena data. Inform players and review your privacy, support and exclusion policies before opening access. The website has privileged account operations through stored procedures. Keep its service account and host private.

## Download and configure

Use the [versioned downloads](https://github.com/DevCuriaRegis/Fernweh-Website/releases/tag/v0.3.0) with SHA256SUMS or use Git. Run the commands as an administrator with sudo. Start with a new installation path.

```sh
sudo apt update
sudo apt install git python3 python3-pymysql gunicorn mariadb-client caddy
git clone --branch v0.3.0 --depth 1 https://github.com/DevCuriaRegis/Fernweh-Website.git
cd Fernweh-Website
sudo useradd --system --user-group --home-dir /var/lib/realmweb --shell /usr/sbin/nologin realmweb
sudo install -d -m 755 /opt/realmweb
sudo cp -R . /opt/realmweb/
cd /opt/realmweb
sudo install -d -o root -g realmweb -m 750 /etc/realmweb
sudo install -o root -g realmweb -m 640 community/example.toml /etc/realmweb/site.toml
sudoedit /etc/realmweb/site.toml
```

For an archive, compare its digest with the matching line using `sha256sum Fernweh-Website-v0.3.0.tar.gz` or the ZIP filename. Extract, enter the top directory and continue at useradd. Keep the application owned by root. Only dist/site needs to be readable by Caddy.

| Section | Set before installation |
| --- | --- |
| site | Lowercase HTTPS domain without scheme, display name, optional brand file, registration flag and numeric preview account ID. Zero disables preview. |
| realm | Public realmlist address, probe host and auth/world TCP ports, actual realmlist ID and uppercase alphanumeric bot account prefix. The prefix is reserved for bots. |
| database | Existing auth, characters and world schema names, a new portal schema, service login and Unix socket. Use simple identifiers. |
| mail | Sender, support address, login, service name, implicit TLS host and port and hourly/daily attempt limits. Leave disabled initially. |

Fernweh is the private demonstration identity. For public hosting supply your own logo and icon per [BRANDING.md](../BRANDING.md). Put the brand file and WebPs in /etc/realmweb, set site.brand to its absolute path and match site.name exactly. Use letters, digits, spaces, periods or hyphens. Review editorial content in src/content.py, login in community/gate.html, the declaration and local privacy/support text. Keep attribution. Rebuild after changing domain or branding.

## Build and migrate

```sh
cd /opt/realmweb
sudo python3 community/prepare.py site
python3 community/smoke.py
sudo python3 community/prepare.py sql > "$HOME/realmweb-001.sql"
less "$HOME/realmweb-001.sql"
sudo mariadb < "$HOME/realmweb-001.sql"
sudo -u realmweb mariadb realm_web -e 'SELECT * FROM portal_status'
```

Replace realm_web in the check if renamed. The migration targets a fresh schema and new users. It creates four locked definers named fernweh_views, fernweh_gate, fernweh_review and fernweh_security. Check for name collisions first. The DBA needs authority to create schemas, users, definers, routines and views and grant column permissions. Do not use DBA credentials in the service. The web user receives SELECT on portal views and EXECUTE on specific routines. Registration creates a locked pending account, adds its realm row and then unlocks it. Audit a failed registration before retrying. Disabling registration at the web layer does not revoke the procedure grant. Revoke EXECUTE on portal_register_public from the web user if you want a database-level closure as well.

Default authentication maps the local OS user realmweb to the same MariaDB user via unix_socket. For local TCP use an empty socket, host 127.0.0.1, the actual port and an absolute password_file outside the checkout, readable only by the service. Have your DBA provision password authentication and adapt the web user's host in CREATE USER and GRANT statements to match the connection. Keep definers locked. Do not expose the database publicly.

DDL commits incrementally. Stop on errors. Compare missing columns against community/001.sql.in and the realm schema. Restore the preinstall state or remove only the newly created portal schema and five newly created service users before trying again. Never import the older snapshot migrations into this schema.

## Serve over HTTPS

Point your own hostname at the web server and allow inbound TCP 80 and 443. Keep the backend on the local socket. Install the supplied units and inspect the site block before merging it into Caddy.

```sh
sudo install -m 644 community/realmweb.{socket,service} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now realmweb.socket
sudo systemctl start realmweb.service
sudoedit /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

Copy the block in [community/Caddyfile](../community/Caddyfile) into the active configuration, replacing realm.example.org with site.domain. Caddy obtains the certificate. Forward the original host and overwrite the client IP and scheme as shown. Avoid additional proxies unless trusted headers are configured. Do not directly expose Gunicorn or serve application source. Keep one worker because sessions, CSRF state and throttles are in memory. Restarting it signs website users out. Use the socket unit at boot.

Check /realmstatus/, /armory/, /login/ and /client/. Realm status reads realmlist and uptime, probes both configured ports and counts online characters by account prefix. Missing heartbeats affect uptime. It cannot identify bots outside that naming convention. Armory reads saved equipment and stats. Do not enable registration until an isolated account can sign in with both website and game. Set site.registration to true and restart realmweb.service when ready. Website login excludes accounts using game OTP. Character recovery provides eligibility checks and private history only.

## Local art and data

Use only files you have rights to display. Without catalogs the site uses local identity art, text, numbered skills and basic world item stats. Talent, reputation, zone, recipe, enhancement and home-location detail is limited. No client extraction is necessary. Standard single-spec views work without custom modules.

To add licensed PNGs place lowercase files in community/icons, readable by realmweb. Optional sprite sheets are i6races.png (8 by 4 tiles) and classes7b.png (4 by 4). The faction files are inv_bannerpvp_01.png and inv_bannerpvp_02.png. Add catalog.json beside site.toml for display-ID icons, for example:

```json
{"icons":{"123":"example_helm"},"enchants":{},"spells":{},"sets":{}}
```

Install example_helm.png in the icons folder. Use trusted, reviewed metadata only. Optional zones.json maps string IDs to area names. The other internal JSON formats in sheet.py, skills7.py and recovery.py require compatible operator-prepared catalogs. No converter is bundled. Preserve local files separately during upgrades.

## Royal Post

Set site.preview_account_id to your own numeric account ID and sign in at /account/email/preview/. Keep the ID current if accounts are removed. Email addresses and verification hashes live in /var/lib/realmweb/addresses.sqlite. Protect and back up this directory. Verification requires login and a confirmation POST within one hour. Pending addresses never replace a verified address on a GET. There is no scheduled resend or password reset by email.

After provider approval, configure mail settings for authenticated implicit TLS, normally port 465. Use an application password and your own authorized sender. On the host, run:

```sh
sudo bash -c 'umask 077; read -rs -p "SMTP application password: " p </dev/tty && printf "%s" "$p" > /etc/realmweb/smtp'
sudo systemctl edit realmweb.service
```

Add the following drop-in.

```ini
[Service]
LoadCredential=smtp:/etc/realmweb/smtp
```

Set mail.enabled to true and restart realmweb.service. Delivery is synchronous and limited. Attempts, including uncertain submissions, count toward the limits. Use a controlled recipient first. Revert the flag and restart to disable. Do not store passwords in Git, URLs, shell arguments or mail logs.

## Updates and diagnosis

Keep /etc/realmweb, /var/lib/realmweb and database backups outside the code directory. For v0.2.0 and earlier install alongside the original site with a new schema. Snapshot data is not an account migration. For later upgrades compare example.toml, read CHANGELOG.md, apply only new numbered migrations in order, rebuild templates in the replacement checkout, restore local assets and switch during a maintenance window. Reload systemd if units changed. Keep a previous code copy and matching database and state backups for rollback. Do not rerun 001 on an existing schema.

| Symptom | Check |
| --- | --- |
| 502 | Inspect systemctl status realmweb.socket realmweb.service and journalctl -u realmweb.service. Confirm the caddy user owns the socket. |
| 403 on login or forms | Confirm HTTPS, site.domain, proxy headers, same-origin form submission and cookies. Check registration switch. |
| Missing art or layout | Rebuild dist/site and check Caddy read permissions and the static route. |
| Empty initial Armory | Enter a name fragment. For missing characters check deleteDate, account prefix, saved records and SELECT grants. |
| Unavailable status | Check portal_status as realmweb, realm ID, locked definer grants and reachability from the application host. |
| Mail paused | Check both the enable flag and service credential. Inspect redacted journal events without logging message contents. |
