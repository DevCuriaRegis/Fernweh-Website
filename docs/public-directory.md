# Public Living Armory · operating guide

**Status** · v0.2.0 review candidate. Keep production closed pending an authorized DBA review, [restricted staging validation](restricted-staging.md), player notification and a separate release decision. The original [private validation instructions](living-armory.md) apply to version 1 only.

## Public rule

Every saved, named character at level 1–70 on a normal realm account is discoverable after synchronization. Both online and offline characters are included. No last-login cutoff or individual approval file is used. An active record has a matching account, no deletion timestamp and a recognized TBC race and class. Unrecognized data stops the export for review. Exclude GM accounts, marked internal characters, synthetic fixtures, removals and orphaned rows. Do not point the exporter at a validation database.

The website shows saved state and the last successful export time in UTC. The browser never requests a database refresh. The directory is public and can be enumerated. Keys protect internal numbers but are shareable links. Names are searchable with 2–12 letters. Leave the field blank to browse, combine class, race, faction, level bounds and guild filters, and page six records at a time. Equal lower and upper bounds select an exact level. Links retain the filters.

The exporter derives a 128-bit profile key from HMAC-SHA256 of a domain-specific character GUID with a stable, realm-specific private identity key. No GUID or account identifier crosses the boundary. Renames retain the URL, and a deletion removes the profile in the next successful generation. Preserve the identity key separately from the transport secret. Never reuse GUIDs across owners. A GUID reassignment or restored database requires suppression and an identity review before reopening. Changing the identity key invalidates all links and suppression keys.

### Player communication and removal

Publish [the player notice](player-notice.md) before activation in the realm onboarding and announcement channels. Confirm in-game support tickets are enabled, staffed and usable, or replace the contact wording in the notice and directory_ui.py with an approved channel. The directory adds the notice to Start, Support and Privacy and links it from search and profiles. No announcement has been sent.

1. Accept a private “Armory privacy” ticket from the character. Verify ownership through trusted operator tools without asking for credentials. Record only a restricted case reference, link, action and time.
2. For immediate suppression add the 32-character lowercase public key to the web-side excluded.txt using an atomic file replacement. Keep one key per line. Verify absence from search, direct link and portrait, including during delayed service. If an urgent request cannot be applied, close the Armory route.
3. Mirror the key in the exporter-side excluded.txt and have the policy operator mark the GUID removed in character_policy. Remove all cached transfers and backups according to the approved retention schedule. Verify two fresh synchronization cycles. Keep the web suppression through recovery and rollback. Removal across a rename works because the key is stable. Lost keys, account transfers and restored GUIDs need operator review.
4. Both excluded.txt files are required, even when empty. Treat them as private operator state. Restore a listing only following verified consent to reverse a removal. Third-party copies are outside operator control.

## Database proposal

### Existing II-B installations

Keep discovery off. Compare the installed definitions to the accepted II-B version. Review only the [upgrade delta](../deployment/directory-upgrade-review.sql.in) with a separate DBA authorization. Back up the three policy tables, view definitions and effective grants privately. Require a single disabled control row, an idle exporter and a verified restore rehearsal. Apply the three changes in order only after approval. Compare policy rows, definer, dependencies, grants and disabled results again. On any difference keep the route closed, stop and restore the reviewed definitions. Before reverting the enum, securely retain and reconcile any ordinary exceptions. Never truncate or coerce them into another category.

The prefix must contain 1–32 ASCII letters or digits. Reserve it during account creation. Audit matching accounts privately against the bot registry before activation and regularly thereafter. Matching alone can mislabel a human. For confirmed human collisions only, a policy operator can assign account_policy.kind = ordinary. Never overwrite internal or fixture entries. This exception suppresses only the prefix badge. Explicit character markers and active bot events still count. GM, deletion and character exclusions still win. An unresolved collision blocks launch. Do not publish the audit or any account identifier.

### New installations

Review [directory-review.sql.in](../deployment/directory-review.sql.in) with the DBA. It is a proposal for a new schema and new principals. Never apply it to an existing reader. Do not run it as part of a site build or an automatic migration. DDL may commit partially. Review each statement, require a verified backup and stop on conflicts. Source schema names in this release are characters, realmd and tbcmangos. Adapt only after checking the installed migrations and update the exporter’s fixed world schema consistently if needed.

- The locked fw_dir_views principal has column SELECT on the required source relations. Only this locked definer evaluates the account link, privilege level and PlayerBots account prefix. The six reader views omit account data, bank and bag contents, notes, chat and mail. The internal eligible view and all exception tables remain inaccessible to the reader.
- A DBA must separately supply an unprivileged fw_directory account for 127.0.0.1 with a unique strong password and no other matching host entries. The proposal grants SELECT on six views and only listed world columns. No database password is part of the SQL. Review effective rights for both accounts including PUBLIC, default roles and grant options. Check that raw character, authentication and private columns are denied. Do not test with writes. Keep MariaDB bound to loopback without tunnels, forwarding or public firewall exceptions.
- The procedure starts with policy_control disabled. Under separate approval, a policy administrator must populate non-GM internal and fixture account or character exceptions before activation. Reserve private test identities on every copy of the source. Use account_policy for entire account groups and character_policy for individual exceptions. Neither table is a player whitelist. Production creation procedures must mark new internal and test identities before the first export. Never let the exporter write these tables.
- Set the protected bot_prefix to the installed randomBotAccountPrefix after verifying the prefix is reserved and matches the realm collation. The PlayerBots module uses LIKE with this prefix. Check wildcard characters carefully. The locked view also recognizes unexpired positive owner-zero add events and explicit playerbot exceptions. A missing prefix prevents activation. No arbitrary account names or numbers leave the definer. An ordinary player temporarily controlled by party AI cannot always be identified from persisted records. The badge indicates saved bot classification, not current control.
- The schema uses the same guild ID and zero-based rank index as Guild.cpp. A character’s guild rank is a display name only. Arena membership maps to 2v2, 3v3 and 5v5. Personal and team rating are distinct. Games and wins are the member’s saved season counts. Empty memberships and missing stats are omitted. Current honor and arena balances are separate from lifetime and daily kill counts.
- Character health and optional character_stats can have different save times. The public build displays the saved active allocation only. The highest non-disabled rank counts once. The private version retains its optional second-build support. All 19 positions use bag zero, slots 0–18, instance and owner checks and template equality. A bad link aborts the generation. Static item definitions may be MyISAM. Freeze definition updates while exporting. See [the original accuracy notes](living-armory.md) for base scaling and media restrictions.

After policy review and explicit DBA authorization, set the single policy_control record ready only for restricted integration testing. Disabling it stops refresh. To stop visibility immediately close the route or remove web-side minimum.txt. Keep the web state directory outside the application.

## Three isolated processes

Use CPython 3.12. Use independent OS identities and restrictive ACLs. Do not reuse private test files, keys or snapshots. Keep secrets and transfer state outside Git. Replace the example paths with local absolute paths.

### Realm-side exporter

1. Install the pinned PyMySQL dependency from armory/requirements.txt in a dedicated environment. Copy [directory.example.toml](../armory/directory.example.toml) outside the checkout. Provide the ten local English WDBC tables listed in [the catalog requirements](living-armory.md). Do not ship game data.
2. Alongside directory.toml provide directory.secret with the local reader password, identity.hex and public.hex with distinct 32-byte random keys encoded as 64 hex characters each, and excluded.txt. Only the transport authentication key public.hex is also installed on the receiving host. Despite its filename it is a secret. Generate keys through an approved secret manager.
3. Start with one export. Then choose either an operator timer for the one-shot command or the watch loop. Use one worker with no overlapping runs.

```sh
python3 -IB armory/directory_export.py /private/export/directory.toml
python3 -IB armory/directory_export.py /private/export/directory.toml --watch
```

A read-only consistent transaction loads the visible directory and batches item and spell lookups. The watch interval defaults to 60 seconds with a 15–120 second range. Failed jobs retain the last good file and retry at the next interval. Supervise the worker and alert on failures or delayed generations. The signed file is capped at 32 MiB. Monitor real sizes and memory use before rollout. Never silently truncate the directory. Oversize generations require a separately designed transport change.

### Private transfer and receiving host

Transfer directory.snapshot only over an authenticated encrypted channel. Pin the server identity. Use a drop-only account and private inbox. Transfer to a temporary file and atomically rename it in the inbox. Do not permit the sender to modify web policy or secrets. On the receiving host prepare a separate state directory with public.hex, excluded.txt and minimum.txt initially containing 0. Use only one trusted receiver. Have a supervised transfer completion hook run the following after each fresh upload.

```sh
python3 -IB armory/receive.py /private/inbox/directory.snapshot /private/web
```

The receiver verifies HMAC, version, schema and timestamp, rejects generations at or below its stored time floor and refuses files aged 120 seconds or more. It advances the floor before publishing the signed copy. Interrupted installation may temporarily close directory access. Send a newer generation to recover. Preserve minimum.txt through restarts. Do not restore an older floor. The web service reads these files and cannot write them. On Unix, the receiver writes owner-only files. Use a controlled service identity or an ACL-aware publishing supervisor that gives the web process read access without granting it write access. Keep clocks synchronized.

HMAC authenticates bytes and does not encrypt them. Either key holder could sign, so both hosts must be trusted. Web reads mark data delayed after 120 seconds or upon file read failure and expire it at 300 seconds. Privacy suppressions apply even to cached copies. Missing policy files cause 503. No demonstration data is substituted.

### Website and rollback

From a clean, reviewed Git checkout, run `python3 -IB tools/public_directory_package.py /private/build/web.zip` to package the committed web runtime. The explicit file list excludes both database readers, demonstration fixtures, tests, view proposals and private state. Keep the separate source archive with the release for operators and license compliance. The demonstration command requires the source archive.

For private testing only use `python3 -IB armory/app.py --public-directory /private/web`. For the release candidate set FERNWEH_PUBLIC_STATE to the absolute web state directory. Load public_wsgi:application on loopback with a maintained WSGI server and the extracted package root on its import path. Never expose the source directory or run the development server publicly. The entry point accepts only version 2. There is no approved.toml gate. An empty approved-character list from Phase II must never be used as a substitute for privacy exclusions.

Adapt the [proxy reference](../deployment/armory-staging.caddy) behind restricted HTTPS. Overwrite X-Armory-Peer at the trusted loopback proxy. Do not log addresses or queries. Preserve CSP permitting same-origin form submissions and no-store. Enforce shared limits and request size bounds at the edge. The per-process budgets remain 30 searches or profiles per peer per minute, 600 combined and a separate icon limit. Verify timeouts, rate limits across workers, TLS, local media rights and policy links.

Before release, test the actual approved view grants, player notice channel, SQL classifications, character save accuracy, a rename, a deletion, active bot cases, guild ranks, active talents, PvP fields, privacy removal, two fresh transfers, outage expiry, recovery and rollback on a restricted host. Obtain separate owner approval before cutover. Preserve the previous static root and proxy configuration. On failure close the directory, restore that root and configuration, verify the baseline homepage and Armory, stop the exporter and receiver and restrict obsolete copies. Never restore withdrawn records. No character rollback is needed.

### Repeatable checks

```sh
python3 -IB -m unittest discover -s tests
python3 -IB tools/directory_check.py --cycles
```

The suite runs the view SELECT bodies as temporary SQLite views over invented data. It does not execute MariaDB grants or establish real privilege semantics. The second command performs local HTTP rollback, three timed refreshes and synthetic throughput trials. Omit --cycles for the short run. The old static archive remains an independent fallback.
