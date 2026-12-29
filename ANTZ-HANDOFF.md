# Engineering handoff for Antz

Fernweh Website v0.4.0-ONE-preview.1 brings native MaNGOS ONE support into the existing Fernweh application. This is a developer evaluation build. Start with [the installation guide](docs/INSTALL.md) on a private test realm. A useful first check is to register a synthetic account on the website, log into the existing game server, save a new character and inspect that character in the Living Armory.

## Reference points

| Project | Reference | Evidence |
| --- | --- | --- |
| Fernweh | 83bc5ab80b485aa22803c423ddd1aa13ad4384c8 | Verified engineering checkpoint. The owner retains the private source archive and tag. |
| [MaNGOS ONE server](https://github.com/mangosone/server) | 00afcf6f36f669e07659d767eb02a62415690a47 | Native reference realm, TBC build 8606 |
| [MaNGOS ONE database](https://github.com/mangosone/database) | 157610b7bf32d8174fc857778cb6ba188854becf | Reference auth, characters and world layouts |
| [CMaNGOS-TBC](https://github.com/cmangos/mangos-tbc) | 91bab52341719d77361a073c6e04b2dcee46f9f6 | Comparison baseline with auth s2474, characters s2493 and world s2496. Regression checks used the exported schema shape. |

Newer revisions and customized schemas need a fresh comparison of policies, procedure signatures and field layouts. No core patch, special race or class combination, achievement module or game data migration is required.

## Design

One Python WSGI application handles navigation, forms, cookie sessions, Armory rendering, forums, Royal Administration and Realm Foundry. The installer selects one backend for the entire deployment. Each site needs its own database identities and runtime. The source is shared. Application code reads the restricted portal contract. Locked MariaDB definers project the game schemas and perform narrowly scoped writes. The paired SQL templates keep the grant differences reviewable and are derived from the checkpoint's portal definitions. Keep both templates under review together.

* community/realm_adapter.py selects native registration, login and password-change behavior. CMaNGOS uses its existing verifier interface. ONE maintains the native account hash and verifier pair together, handles the pre-first-game-login case and clears the native session key on password rotation. Account lock, ban, eligibility, CSRF, origin, cookie and session controls remain in the request path. Use a local development realm with the expected native policies.
* sql/one.sql.in maps login restrictions and cooldowns, and projects packed item_instance words. Zero-based offsets include template 3, count 14, enchantment words 22–54, signed property 56 and durability 58. The inventory joins cross-check owner, GUID and template. Public equipment and private bag, bank and active quest views are separate. Malformed records can be omitted. CMaNGOS reads its existing item fields.
* community/one_world.py adapts actor and role quest relations, faction columns, display identifiers and the native build 8606 Spell.dbc. Offline builders generate a local SQLite Encyclopedia and profession ledger. The portal needs no general world read account. Realm observations use a separate read-only job. Status probes use local listeners, realm flags and the uptime heartbeat.
* community/talent_pack.py and tools/catalogs.py accept valid horizontal talent dependencies and reject cycles and duplicate cells. The calculator and Armory use the same nodes. Missing or invalid chain data disables detailed talent output. The owner binding uses ID, uppercase username and creation date. A website owner receives no additional game privileges.

## Verification evidence

The engineering checkpoint demonstrated website registration, game authentication, character creation, world entry, saved equipment, logout statistics, session revocation and password rotation on the native reference realm. These results predate the packaging changes.

For this preview, two isolated MariaDB instances with networking disabled received game table definitions and synthetic fixtures. Both profiles passed portal installation, named view reads, denial of direct game table reads, duplicate-install rejection, HTTPS registration and login, ordinary-user administration denial, owner access and equipped Armory rendering. ONE also displayed a packed test item and a private quest. The test CMaNGOS schema omitted the optional achievement, bot registry and dual-spec tables.

A local English build 8606 catalog run produced nine class calculators, 579 talent nodes and 115 trained-rank mappings. The ONE world import indexed 23,860 items, 18,287 creatures, 6,483 quests and 28,049 spells without terrain inputs. HTTPS checks covered a class and race guide, item and quest pages, professions, talents and reputation. Counts depend on world revision and filters. No generated records are included.

## Limits and next engineering objectives

1. Independently repeat [acceptance](docs/OPERATIONS.md) against an existing stock ONE development realm. The packaged edition has not had a fresh graphical game-client or Windows browser acceptance run. The CMaNGOS preview test used disposable schema fixtures without a running core. Test login, password rotation, saved characters, guild and arena pages under the target core before wider use.
2. Realm ID 1 and one site per MariaDB instance are fixed. The system assumes local sockets, loopback service probes and an English build 8606 catalog. Other realm IDs, remote database topologies, custom MFA and nonstandard account policies need review. The FWBOT prefix is a convention, not a complete bot registry. Ranking data may include bots on customized realms.
3. ONE uses the saved single talent specialization. No custom dual-spec tables, Achiever integration or award rankings are installed. CMaNGOS uses the same portable single-spec projection. The private inventory and active quest panels are ONE-only. Saves are snapshots. Missing character_stats rows require the realm operator to review logout statistics settings. The installer never restarts or reconfigures a game server.
4. ONE lacks direct equivalents of the CMaNGOS creature_spell_list and instance_dungeon_encounters relations. Terrain links need compatible area grids. Local catalogs and imagery are optional. Raw spell descriptions can contain unresolved tokens. Racial ability details and complete personal recipe mappings require additional operator inputs. Historical extension guides do not assert gameplay support.
5. Email delivery is disabled. No automatic background scheduler, production hardening, live upgrade or migration of portal history is included. Recovery checks do not move characters. Test destructive owner actions only with disposable data. Review packed-item query performance and privacy on realistic populations before broader testing.

For a useful issue report, include the backend, core and database revisions, failing route, relevant schema column names and anonymized expected and actual behavior. Omit credentials, login proofs, player names, private addresses, logs containing personal information and game assets.
