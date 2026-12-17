# v0.2.0 — Fernweh Realms: The Living Armory

Proposed source release for review. No hosted service is required to build the original site or run the demonstration.

## What changes

Browse saved characters by partial name, level, faction, guild, race and class. Inspect equipment, active talents, guild rank, saved stats, honor and available arena results. Profiles follow renames. The connected edition discovers eligible saved characters automatically and labels identified PlayerBots. The web service accepts authenticated v2 snapshots and enforces local removals even during a delayed refresh.

- [Offline and demonstration instructions](../README.md)
- [Public policy and database review](public-directory.md)
- [Player notice draft](player-notice.md)
- [Restricted staging and rollback](restricted-staging.md)
- [License and distribution terms](../LICENSING.md)

The source ZIP contains code, tests, original site materials and operator references. The separate web ZIP contains only the runtime and its notices. Build the latter from a committed Git checkout. Neither supplies a game client, game definitions, player profiles, keys or a configured realm. Game data and client media require an independent rights review before use or transfer. Preserve the attribution, software licenses and reserved marks policy. Do not imply endorsement of a fork.

## Reproduce the positive trial

Run on a trusted, isolated Windows development machine with Python 3.12, the pinned [driver](../armory/requirements.txt), MariaDB 10.11 Windows binaries, a matching CMaNGOS TBC source checkout, a compatible TBC-DB full SQL gzip and locally authorized English 2.4.3 DBC files. Use trusted inputs only. The harness executes selected upstream table definitions and world INSERT statements as the disposable administrator. Never supply a realm export. Use an empty, access-restricted scratch parent outside Git. Run without elevation and with assertions enabled.

```powershell
python -IB tools/disposable_trial.py --bin D:/lab/mariadb/bin --core D:/lab/mangos-tbc --world D:/lab/world.sql.gz --dbc D:/lab/dbc --scratch D:/lab/scratch --interval 60
```

For an upgrade rehearsal append `--previous D:/lab/II-B/deployment/directory-review.sql.in` using the unchanged earlier proposal. The harness verifies its digest. Omit this option for a new isolated schema. Existing services and production credentials are never needed. The harness creates a temporary data directory and fresh secrets, verifies the server path, loopback binding and ephemeral port, tests the disabled gate and reader denials, and enables discovery only in that disposable instance. It runs three automatic scheduled exports through a local inbox, receiver and HTTP server. It shuts down its instance and removes its temporary directory on normal completion. After a forced interruption inspect only the trial process and its own scratch directory before cleanup.

Synthetic rows exercise the presentation and database joins. The equipment mix checks all slots and is not a legal class loadout test. SQL ticket storage checks do not verify gameplay or staff response. This trial uses a local file copy and does not test SSH. No test result authorizes opening discovery, changing an installed reader or deploying a service.

## Before release

Confirm an authorized player can submit a private ticket, update it and receive a response from a designated GM. Check that staff can verify ownership, suppress the profile, confirm its absence after two refreshes, close the case and handle a player without character access. Approve a fallback contact and response target. Until the drill passes, do not advertise the ticket channel as operational. Verify the specific realm schema, game saves and bot prefix exceptions separately. Require approved notices, media rights, privacy controls, host tests and rollback before opening a directory.
