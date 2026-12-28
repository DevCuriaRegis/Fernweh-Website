![Lanterns at the bridge to Fernweh](docs/images/fernweh-banner.jpg)

# Fernweh Realms · Community Release

**v0.3.0** brings the server-rendered website to independently operated CMaNGOS-TBC realms. The connected portal reads saved characters through MariaDB views. Your server handles registration, sessions and optional email locally.

**[Install on Ubuntu](docs/install.md)** · [Configuration](community/example.toml) · [Changes](CHANGELOG.md) · [Credits](THIRD_PARTY.md) · [Licenses](LICENSING.md)

## Experimental release candidate

[Download v0.4.0-rc.1 — The Renaissance](https://github.com/DevCuriaRegis/Fernweh-Website/releases/tag/v0.4.0-rc.1) as an experimental prerelease. Read the [candidate installation and acceptance notes](docs/v0.4.0-rc.1-preview.md). Use the named release archives rather than GitHub's automatically generated source archives. Independent Foundry acceptance remains pending; v0.3.0 remains stable.

## What players can do

- Read the Chronicle, guides, patch notes and articles in the ornamental website.
- Check uptime, player counts and prefix-based PlayerBot counts.
- Search the Living Armory by name, guild or arena team. Character listings require a name fragment. Advanced filters, sorting and result links survive a refresh.
- Inspect saved character profiles, gear, guild rosters and arena records. Optional local catalogs add detail.
- Register through Guardian Gate when enabled, sign in, inspect characters, review recovery eligibility, manage sessions, change passwords and review security events.
- Save a pending email address and confirm a replacement through a signed-in, explicit action when the operator enables SMTP.

Registration and outbound mail start disabled. Recovery records a check only. It cannot move characters or reset a forgotten password. The distribution excludes game client data, proprietary sprites, unlicensed artwork and custom dual-spec tables. See the [asset guide](docs/install.md#local-art-and-data).

## Try the build

From the repository root with Python 3.12 and PyMySQL installed, run these commands without a game server.

```sh
FERNWEH_CONFIG="$PWD/community/example.toml" python3 community/prepare.py site
python3 community/smoke.py
```

The generated HTML supplies templates. Serve the connected edition through the WSGI service. Publishing the template directory alone would expose sample pages and omit all account functionality.

## Project editions

The [opening static edition and snapshot demonstration](docs/opening-editions.md) remain available. Their deployment instructions and signed snapshot formats apply only to those editions. New connected installations use [community/](community/) and a dedicated portal schema.

Curia Regis and contributors maintain Fernweh. Thanks to the CMaNGOS community, the typeface authors and the maintainers of Python, MariaDB, PyMySQL, Gunicorn and Caddy. This independent project has no affiliation with Blizzard Entertainment.

Software follows MPL-2.0. See [licensing](LICENSING.md) for editorial, artwork and font terms. Read the [identity policy](TRADEMARKS.md) before running a public fork. [Contributions](CONTRIBUTING.md) and [security reports](SECURITY.md) are welcome.
