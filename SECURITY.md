# Security and privacy

The [Living Armory](docs/living-armory.md) is a separate staging application. Do not run its preview server publicly. Keep the realm reader, keys, character roster and signed snapshots outside any public directory. The database identity must have column-level SELECT only. Never grant it access to authentication data. Treat leaked signed files as a privacy incident even if the signature is intact. Disable affected routes, revoke exposed credentials, refresh the approved roster and verify a clean projection before reopening.

The public edition produces static files. Account handling, user submissions and connections to game services are outside its scope. Only the extracted public archive belongs under a web root.

For a suspected vulnerability, use GitHub’s private vulnerability reporting option if enabled. Otherwise request a private contact from the maintainers without posting the details. Do not put credentials, personal information, private host details, exploit material or unredacted logs in an issue.

Provide the affected revision, local reproduction steps using invented data, impact and any suggested fix. Test only on an isolated copy you control. If a secret was disclosed, its owner should revoke or rotate it promptly and review access records. Removing the visible text alone cannot invalidate a credential.

Before publishing a release, review all staged paths and history intended for publication, verify the media manifest, run the publication tests and check the extracted document root. Record any accepted risks privately.
