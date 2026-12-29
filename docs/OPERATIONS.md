# Verification, upgrades and rollback

## Acceptance

1. Verify archive checksums from a separately trusted copy, then run python3 -B tools/verify.py on a clean extraction. Extras, missing files, symlinks and altered contents should fail. Run the application with -B to avoid writing Python caches into the source.
2. Run python3 -B manage.py verify "$HOME/fernweh-run". Check the selected profile and owner state. Confirm localhost-only listeners, certificate verification, no public web port and no outbound mail. An offline realm may legitimately report unavailable uptime.
3. Test the homepage, /login/, /realmstatus/live/, /forums/, /armory/ and /privacy/. Confirm registration is initially closed. With a controlled test account, check that /administration/ returns 404. Bind the intended owner separately and verify only that account can open the management console.
4. On a disposable realm only, enable registration temporarily. Use a fresh synthetic name at /account/. Verify website login, then native game login using the realm's normal client. Create a test character, enter the world, equip an item and log out. Check /account/characters/, /armory/ and /armory/compare/. Confirm another user cannot see the first user's private inventory. Verify the native account's expansion, realm membership and ordinary security level. Disable registration afterwards.
5. After local catalog generation verify /guide/talents/, /guide/classes/warrior/, /guide/races/human/, /guide/professions/, /database/item/25/ and a known local quest. Test a trained higher rank, reputation, an occupied guild and arena team using permitted fixtures. Check website password rotation, old session invalidation and game login only on a disposable test identity.

## Upgrade

This preview has no in-place migration from another edition. Preserve the previous source and runtime. Record the prior revision, listener, owner binding, grants and enabled features. Stop both website processes and any importer jobs. Back up the complete private runtime, prior configuration, approved local resources and databases including definers and grants. Use a consistent stopped snapshot or the database administrator's tested backup procedure. Verify a restore on a disconnected instance before switching.

For an earlier release or different backend, provision a separate instance with matching test game schemas and install the preview fresh. Do not replay another edition's SQL, session data, credentials or typed configuration into this profile. No existing posts, player records or progression are migrated. Re-enter presentation settings and bind a test owner. Run acceptance, then change only the private test tunnel. For identical builds restored to a different path, regenerate the path-dependent Caddyfile and review site.toml's password_file before starting.

## Rollback

Stop the preview foreground processes with Ctrl+C. Stop optional readers and close the SSH tunnel. Revert only the test hosts entry and trusted certificate for this deployment. Restore the previous website and tunnel from their preserved locations. An inactive new portal can stay isolated for investigation. Have the DBA lock the new runtime and optional reader accounts if retiring it. Do not drop game databases or run broad cleanup statements.

A partial DDL install requires the DBA to compare objects against the generated scripts. Restore the pre-installation snapshot on a separate test instance for a clean retry. Stopping the website does not undo account registrations, password changes or game saves. Reverting a database snapshot discards later writes. Keep the failed instance separate and reconcile any changes before an authorized replacement. Repeat the status, login and permission checks after rollback.

## Recreate release bytes

From a clean extraction run `python3 -B tools/package.py "$HOME/preview-rebuild"` with an absent output directory. The builder verifies the inventory first, sorts file names and fixes timestamps, archive names, permissions and ownership metadata. Compare both SHA-256 digests with the separate release checksums. Use the same Python 3.12 and zlib implementation for byte comparisons. A different compression library may produce different archive bytes. The extracted inventory remains independently checkable.
