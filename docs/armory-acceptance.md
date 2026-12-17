# Armory verification and recovery

Run these checks on an isolated machine. Never create, reset or change a real character as a test. Keep identifiers and screen captures from private realms out of tickets and Git.

## Repeatable checks

Use CPython 3.12 at the repository root. No database driver is required for this suite.

```sh
python3 -IB -m unittest discover -s tests -v
python3 -IB tools/public_build.py --origin https://realm.example
python3 -IB tools/public_build.py --origin https://fernweh.curiaregis.dev
python3 -IB armory/app.py --demo
```

The origin string controls output metadata. The build does not contact that host. The second build must reproduce the [recorded opening archive](../CHANGELOG.md). Visit [local staging](http://127.0.0.1:18765/armory/). Stop the preview with Ctrl+C.

- Try mixed-case Vaelor, the fragment Val, an absent name, an empty search and both pages of the sample list. Confirm the name field remains usable at 390 pixels and at desktop width.
- Inspect all 19 slots on Vaelor. Open the head slot, check the illustrative ruby, enchant and set, then close the popover with the keyboard. Compare the empty slots on Valea.
- Open the talent section. Check the active and stored demo builds, unlearned ranks, prerequisites, disclosure control and focus return. These invented miniature trees do not validate real spell data.
- The automated tests also cover signed file rejection, expiry, revocation, SQL projection against synthetic tables, request throttling, input validation, escaping and the original publication and licensing checks.

## Realm acceptance record

Once credential rotation, restricted access and visibility are approved, record the core, dirty patch set, module and schema revisions, client build, locale, capture time and successful save event. Perform independent comparisons on disposable consenting characters using an in-game observer and a separate authorized read-only record viewer. Compare the snapshot to the same save, without changes between observations. Record pass, fail or unavailable for each field without copying personal data into this repository.

| Scenario | Compare |
| --- | --- |
| Creation and privacy | Newly saved opt-in record appears after sync. Omitted, renamed, deleted, bot, internal and revoked records stay hidden. Direct links return 404. |
| Identity | Name, class, race, gender, level, faction, optional guild and portrait permission |
| Empty and full | Compare each equipped slot and instance. Move a test piece to a bag and bank, save and verify its removal. |
| Item details | Base armor, damage range, speed, attributes, required level, quality, socket positions, gems, bonuses, enchants, set, procs, random suffixes and local icons |
| Each class | Compare each of the three trees, individual ranks, point totals and prerequisites. Repeat after allocation and full reset. |
| Dual Specialization | Inspect both builds, switch, save, log out and resync. Confirm which rows are authoritative for an empty second build. |
| Outage | Interrupt a disposable transfer. Verify delayed labeling, hard expiry, 503 and recovery without demo fallback. Exercise urgent removal separately. |
| Hosting | Verify TLS, privacy text, no raw query logs, no credential access, no directory listings, rate limits across workers, no direct WSGI or database exposure and no shared caching. |

Stop on any discrepancy. Never mark a tooltip accurate when it contains unresolved formulas. Check rights to names, descriptions, game icons and portraits before exposing them. Obtain explicit owner approval of the reviewed result and deployment target.

## Release and rollback

1. Retain the last verified static archive, corresponding manifest, server configuration and exact source. Verify restoration on an isolated host first.
2. Deploy a separate candidate behind restricted HTTPS. Keep the old document root intact. Test a complete export and at least two refresh cycles under load. Verify connected pages do not fall back to fictional characters.
3. Only after approval, switch routing to the reviewed candidate. Check search, a known approved character, a missing profile, privacy headers, CSS, fonts, navigation and a non-Armory page. Monitor failures with aggregate counts.
4. On failure, close Armory routes first, switch back to the prior static root and configuration, and verify the old digest and sample labeling. Stop the synchronization job and the candidate service. Revoke reader and transfer access if retiring the candidate. Restrict or purge old projections according to the approved retention policy. Never restore revoked character data to recover availability.
5. No realm schema change or database rollback is required. If a key was exposed, rotate it on both hosts and require a fresh trusted export before reopening.
