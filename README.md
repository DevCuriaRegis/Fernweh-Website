# Fernweh Website v0.4.0-ONE-preview.1

A private engineering preview for existing MaNGOS ONE and CMaNGOS-TBC development realms using The Burning Crusade 2.4.3 build 8606. The site starts on loopback with registration closed, mail disabled and no website owner. No player accounts or game server are supplied.

1. Check the archive against the separately supplied SHA256SUMS. Extract into a new directory, enter the directory and run `python3 -B tools/verify.py`.
2. Follow [installation and owner setup](docs/INSTALL.md) and review [database permissions](docs/DATABASE.md) before applying any SQL.
3. [Generate local resources](docs/RESOURCES.md) for the Encyclopedia, profession guides, talent calculator and enhanced character inspection.
4. Follow [verification, upgrade and rollback](docs/OPERATIONS.md). Review [known limits](ANTZ-HANDOFF.md) before evaluating the result.

Read the [release notes](RELEASE-NOTES.md), [engineering handoff](ANTZ-HANDOFF.md) and [redistribution review](docs/RIGHTS.md). This source package contains the modified software. It needs no earlier Fernweh release or private service. Use a development copy of a realm. Do not expose this preview to the Internet.

Adapted from [Fernweh Website](https://github.com/DevCuriaRegis/Fernweh-Website) by Curia Regis and contributors. Changes include the ONE adapter, schema installation, inventory, catalog generation and artwork fallbacks. Software follows [MPL 2.0](LICENSE). Original and adapted editorial work and eligible artwork follow [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt). See [licensing](LICENSING.md), [credits](THIRD_PARTY.md) and [identity policy](TRADEMARKS.md).
