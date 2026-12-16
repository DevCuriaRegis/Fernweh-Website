# Run your own Fernweh site

Start with a reviewed source archive or checkout, CPython 3.12 and a modern browser with HTML popover support. The builder needs no network access. Use an ordinary user account. The examples assume a POSIX shell and a fresh working directory at the repository root.

## Verify and build

The standard build preserves the original identity for private study and faithful archives. For your own public site, use [independent branding](../BRANDING.md) and follow [the redistribution guide](../LICENSING.md). The optional branded build includes a credits notice and has its own release digest.

```sh
umask 077
sha256sum -c assets/web.sha256
sha256sum -c assets/presentation.sha256
python3 -IB -m unittest discover -s tests -v
python3 -IB tools/public_build.py --origin https://realm.example
```

Use a lowercase HTTPS hostname without a port, path or trailing slash. The origin controls canonical links, the sitemap and robots.txt. The design assumes the domain root. Links to Curia Regis and WoWee are optional outbound references. No active service is contacted by the builder.

Each build prints a directory under `dist/`. The example below uses the directory for the unmodified example build. Substitute the actual directory printed for your build. Start with an empty preview directory.

```sh
release=dist/fernweh-71e1c4c8b905f91b
mkdir preview
tar -xf "$release/public.tar" -C preview
(cd preview && sha256sum -c "../$release/files.sha256")
python3 -IB -m http.server 8000 --bind 127.0.0.1 --directory preview
```

Visit [the local preview](http://127.0.0.1:8000/). Check the Chronicle, topic links, both Armory profiles, equipment popovers and gallery. Stop with Ctrl+C. This preview server is for local inspection only.

On Windows, use PowerShell with Python 3.12 and the included tar utility. The builder and tests already verify the source assets. For the example origin, run the following after building.

```powershell
New-Item -ItemType Directory preview
tar -xf dist/fernweh-71e1c4c8b905f91b/public.tar -C preview
py -3.12 -IB -m http.server 8000 --bind 127.0.0.1 --directory preview
```

## Install on a static host

1. Obtain the necessary distribution permissions. Review the privacy and legal pages against your own hosting, logging and retention practices. Remove any inaccurate claims before going live.
2. Build for your domain. Unpack the verified public archive into a new, empty release directory. Keep the source, Git metadata, archive, configuration and manifest outside the web root.
3. Give your static server read access to files and traversal access to directories. The archive uses mode 0440. On Unix, choose an appropriate reader group and ensure parent directories allow traversal. Keep writes restricted to the release operator.
4. Configure HTTPS, directory indexes and case-sensitive paths. Preserve the status code when serving the custom 404 and 500 documents. The [Caddy example](../deployment/fernweh.caddy) uses a placeholder hostname and root even when the build origin changes. Replace both, review the headers and validate the configuration on your own host. For Caddy, use `caddy validate --adapter caddyfile --config deployment/fernweh.caddy` on your edited copy. Review HSTS before activation.
5. Point your static host at the new directory. Test an article, a font, a missing URL, both sample characters and the sitemap. Verify that no repository files are served and all resource requests stay on your domain. Review the browser console and content security policy.

## Upgrades and recovery

Keep the last working release and its configuration available. Build into a new directory and verify its manifest before switching the document root. If checks fail, restore the previous root and configuration and repeat the checks. There is no application database to migrate.

Archive the reviewed source, media, corresponding licenses, build origin, Python version, manifest and release hashes together. Periodically reconstruct a copy offline. A digest confirms identity against a trusted record. Verify the provenance of that record separately.

## Troubleshooting

- **Asset mismatch** — restore the exact media and OFL notices in [the manifest](../assets/web.sha256). Check line endings before replacing anything.
- **Missing styles** — serve the extracted directory at the domain root. Opening an HTML file directly or mounting under a subpath breaks root-relative links.
- **Existing artifact mismatch** — inspect the previous output and rebuild from a clean copy. The builder refuses to overwrite different bytes.
- **Opening archive test fails** — compare the changed pages against the [recorded release](../CHANGELOG.md). Intentional edits require a reviewed new baseline.
