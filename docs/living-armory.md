# The Living Armory · staging design

This guide covers private version 1 validation. For automatic public discovery, see [the version 2 operator guide](public-directory.md). Keep their readers and secrets separate.

Decision record · 16 December 2026 · Curia Regis

Keep the static opening release reproducible. Run a separate, opt-in Armory application on loopback. A scheduled reader beside the realm projects approved saved rows into an authenticated snapshot. Only a private file crosses the trust boundary. A site request cannot query, wake or modify the realm. No inbound database access, account database or shared filesystem is required between hosts.

## Authority and failure boundaries

1. A restricted operator selects consenting characters by private GUID, expected name and independent random public key. No implicit roster. Suppress deleted records and test and bot classifications by default. Keep service secrets and the identity map outside the project.
2. A read-only MariaDB session reads the selected rows under a consistent snapshot. Static world definitions must be stable during export. The core can save stats or module rows separately. The timestamp describes synchronization, never live state.
3. Read the operator's TBC data locally to resolve ranks, effects, display identifiers and item metadata. Distribute only material for which the operator has permission. Do not ship DBCs or a production export.
4. Write a signed projection atomically to a private path. Use a restricted encrypted channel between hosts. The site verifies authenticity, age and version, then serves validated searches and opaque links from memory. Limit traffic at the edge and in the application. Do not log raw queries, identities or addresses.
5. Retain the last verified copy for a short, bounded interval during outages. Fail closed on expiry. Revoke access immediately at the serving layer for urgent privacy removals. Never substitute samples in connected mode.

The private reader, application, media and proxy must be reviewed independently before any public deployment. Demo data is isolated from connected inputs. The original portal stays untouched until the owner accepts visibility, correctness, recovery and licensing.

## Demonstration and connected operation

Use CPython 3.12. Run `python3 -IB armory/app.py --demo` from the repository root and open [the local Armory](http://127.0.0.1:18765/armory/). This mode needs no Internet, database, credentials or game data. It reuses Fernweh’s local art and renders invented practice trees. The original [static build](self-hosting.md) stays available for archival use. It does not start the Armory.

### Private realm reader

1. Choose a private directory outside the web root and Git. Protect it with owner-only permissions or equivalent ACLs. Use an isolated Python environment with `python3 -m pip install -r armory/requirements.txt`. The optional reader uses PyMySQL. Install it on this host only.
2. Copy [the operator template](../armory/realm.example.toml) to `realm.toml` in that directory. Enter the correct local port, schema names, module switches and DBC directory. The database host is fixed to IPv4 loopback. Run on a trusted replica or beside the realm, never over an Internet-facing database endpoint.
3. Run `python3 -IB armory/permissions.py /private/reader/realm.toml`. It prints column requirements only. A database administrator must independently provision a local, dedicated SELECT-only identity for exactly those fields, ideally over filtered views with the same names. No schema-wide grants, authentication tables, writes, FILE, administrative privileges or grant option. Check effective privileges and schema names before connecting. Store only the database password in `reader.secret` beside the configuration. Never send it to the website.
4. Generate a unique random 32-byte HMAC key with a secure secret manager. Store its 64 hexadecimal characters in `signing.hex` at each protected endpoint. Use different keys for different realms and environments. Both holders can sign data. Keep the website key readable only by its service identity. Switch to asymmetric verification if the receiving host cannot be trusted to sign.
5. Provide local 2.4.3 English WDBC files for Talent, TalentTab, Spell, SpellIcon, SpellDuration, SpellRadius, SpellRange, ItemDisplayInfo, ItemSet and SpellItemEnchantment. Confirm rights before use. The reader expects 27 trees, 579 nodes and specific field widths. This rejects many incompatible layouts but cannot prove the origin or version of arbitrary data.
6. Enter only approved identities. Run `python3 -IB armory/export.py /private/reader/realm.toml`. The job validates and atomically replaces `armory.snapshot` only on success. Schedule this one-shot command every 60 seconds under the reader account, with overlapping runs disabled and exit status monitored. Avoid modifications to world definitions during export. Do not grant the web service permission to run it.

### Private transfer and serving

Use a restricted encrypted transfer channel such as SFTP with host verification and a drop-only identity. Write a temporary file outside the public root and rename on the same volume after successful transfer. HMAC authenticates bytes without encrypting them. Never expose the JSON, signing key, DBCs, source configuration or backups as static downloads. Protect the snapshot directory from untrusted writers and links. Keep clocks synchronized.

On the receiving host place only the snapshot, the signing key and optionally a reviewed `icons/` directory under `/private/site`. It must be distinct from the reader directory. Preview with `python3 -IB armory/app.py --connected /private/site --origin https://realm.example`. Set `--brand /private/identity/brand.toml` for an [independent identity](../BRANDING.md). Preview binds only to 127.0.0.1. Use Ctrl+C to stop. No snapshot or an expired one returns 503 on the Armory.

For a secured staging service use a maintained WSGI server on loopback, with its working directory set to `armory/`. A local WSGI entry point outside the repository can use the following factory. Supply that directory on the server's Python import path. Use one process for the in-memory limiter or enforce a shared limit upstream.

```python
from pathlib import Path
from app import connected
from branding import Brand

application = connected(Path("/private/site"), proxy=True,
                        origin="https://realm.example",
                        brand=Brand.load("/private/identity/brand.toml"))
```

Adapt [the example Caddy configuration](../deployment/armory-staging.caddy) for a restricted staging hostname with access control. It assumes a single directly connected edge proxy, bound upstream on loopback. Restrict direct upstream access to that proxy and overwrite X-Armory-Peer with the observed peer. Never trust client-supplied forwarding headers. Confirm IPv6 handling, timeouts, request size limits, TLS, rate limiting and access logging at the edge. Never use the development runner as a public service. The Phase I static policy disallows form submissions. The WSGI response permits same-origin search forms and blocks scripts and external assets. Avoid conflicting CSP headers. No deployment is automatic.

### Privacy policy defaults

Each roster block requires the private character GUID, exact saved name, a stable opaque key generated independently with `secrets.token_hex(16)`, a kind of player, bot or test, and explicit consent. Keep keys unique and never derive them from account or character numbers. A rename hides the profile until the operator verifies identity and updates the name. Retain the same key for an approved rename. Assign a new key on ownership change. Do not recycle keys. Guild display requires a separate true flag.

Delete-marked or unnamed records never appear. Unknown and unlisted characters are hidden. PlayerBots checks owner-zero positive add events by default, conservatively including stale markers. The module can also use a random-account list unavailable to this reader. Operator classification is mandatory because absence of an event does not prove human ownership. Leave include_bot and include_test disabled. Only disable playerbots when the module is absent. No account identifiers, internal labels or player-written build names travel in the projection.

Search requires 2–12 Unicode letters, uses case folding, returns six matches per page and limits access to 20 pages per query. Narrow the search if necessary. There is no public roster listing in connected mode. Direct URLs are discoverable by people who know the link. They are not an authorization mechanism. Use restricted staging access until visibility is approved.

The reader records the start of the successful snapshot in UTC. Exports taking over two minutes are rejected. Readers serve the last verified state with a delay notice after two minutes or immediately on read failure. At five minutes they stop returning data. Each process rejects older timestamps while running. A valid older signed copy could still be replayed within its lifetime after restart. Remove consent, export and transfer again, then verify a 404. For immediate removal, close access first, clear cached copies and restart with only a fresh roster. Never rely on expiry alone for urgent revocation.

Rate limits are token buckets per process, initially 30 searches or profile views per peer with 30 tokens restored per minute, plus a shared 600 per minute. Icon loads have a separate limit of 360 per peer per minute. IPv6 shares a /64. Limiters retain up to 4,096 peer buckets in memory. No IP appears in the response. Large-scale enumeration still requires upstream controls. Do not retain raw search terms or addresses in access logs.

### Accuracy and media

Saved gear uses the character inventory bag-zero slots 0–18, matched instance ownership, item template IDs and the actual TBC enchantment triples. Random property scaling is not estimated. World spell rows supply effect data and referenced spells. The formatter uses a limited arithmetic grammar, labels base values for level scaling, describes attack power relationships and marks unsupported values unavailable. Check tooltips against the client before release. Regenerate the permissions list after upgrading or changing guild consent. Guild tables are unnecessary without an opted-in guild.

Point totals count the highest non-disabled saved rank for each talent. The active build comes from character_spell. An inactive build is shown only when Dual Specialization has an identifiable saved allocation. Empty and missing inactive builds are ambiguous. Stats may be absent or older than the character save.

The renderer accepts local, rights-cleared WebP images named by the normalized lowercase item or spell icon stem. For approved portraits use `portrait-<publickey>.webp`. Strip metadata, review content, restrict the directory to approved files and restart after changes. Never put player uploads directly into this directory. Without rights-cleared images, existing generic project symbols and a portrait-unavailable notice are used. No CDN, game data archive or proprietary client asset is bundled.

See [acceptance checks and rollback](armory-acceptance.md) before any rollout.
