# Fernweh Website v0.4.0-ONE-preview.1

Developer preview for MaNGOS ONE and CMaNGOS-TBC on build 8606. Prepared for owner review on 29 December 2026.

* Select a native realm adapter at installation. Deploy beside an existing development realm using fresh, restricted portal objects.
* Inspect native equipment, ownership, private ONE inventory and quest logs, guild and arena data, skills, talents, reputation and comparison pages in the shared Fernweh interface.
* Build optional indexes from operator-provided game resources. Resolve same-row talent prerequisites and higher trained ranks locally.
* Use loopback HTTPS, a separate owner identity and generated credentials. Registration starts closed and external delivery stays disabled.
* Retain the reviewed decorative artwork, typography, layout and navigation. Substitute open imagery for reserved or disputed assets.

Read [Antz's engineering handoff](ANTZ-HANDOFF.md) for test scope and outstanding issues. The website requires existing compatible game schemas. It does not install the core. No game-derived catalogs, data archives or vendor programs are bundled. Use a separate instance for upgrades. See [installation](docs/INSTALL.md), [operations](docs/OPERATIONS.md) and [rights](docs/RIGHTS.md).

Source archives carry the same tree in ZIP and TAR.GZ format. INVENTORY.json lists every file, including itself and the checksum manifest. Its two metadata entries omit recursive hashes. SHA256SUMS authenticates the inventory and all payload files when compared with the owner's trusted outer digest. The external SHA256SUMS covers both archives and accompanying handoff files.
