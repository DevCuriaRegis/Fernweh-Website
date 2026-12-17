![Fernweh Realms under an aurora, with a lantern-lit bridge and mountain observatory](docs/images/fernweh-banner.jpg)

# Fernweh Realms · Website

## v0.2.0 · Fernweh Realms — The Living Armory

Review the [release notes and isolated trial](docs/release-v0.2.0.md) and [restricted staging plan](docs/restricted-staging.md). This is a source candidate. Installing it does not enable realm discovery.

The [public directory](docs/public-directory.md) discovers eligible saved characters automatically, including identified PlayerBots. Its separate exporter, transfer validator and WSGI application use version 2 snapshots. No per-character approval file is used. The [database proposal](deployment/directory-review.sql.in) is for DBA review only. Keep the directory offline until the player notice, exclusions, permissions and deployment checks are complete.

## Phase II · Private validation and offline demonstration

This development branch adds character search, saved equipment and talent inspection to the opening website. The optional realm reader runs beside CMaNGOS TBC. The web application reads a signed, time-limited projection and has no database login.

For a local demonstration, run `python3 -IB armory/app.py --demo` from this checkout and visit [the Armory](http://127.0.0.1:18765/armory/). Search for **Vaelor** to inspect two synthetic builds or **Valea** for an empty profile. The miniature training trees are invented. Only the original private validation mode uses a per-character consent roster.

See the [architecture and operator guide](docs/living-armory.md) and [verification steps](docs/armory-acceptance.md). The connected service is for isolated staging pending realm and owner verification. The original offline build below still reproduces the opening edition.

[Visit Fernweh](https://fernweh.curiaregis.dev/) · [Self-hosting](docs/self-hosting.md) · [Contributing](CONTRIBUTING.md) · [Licensing](LICENSING.md) · [Preservation charter](PROJECT-CHARTER.md)

Fernweh began with a wish to share a favorite era of online gaming with the next generation. The Chronicle records the decisions behind a small family realm. The field guide and Armory let readers explore that world without an account.

This repository builds **The Age of Nostalgia**, the public, read-only edition of the site. Its 61 pages run on a static host. The build uses Python’s standard library, and all fonts, illustrations and styles ship locally. No connection to a realm, database or Curia Regis service is required.

![The rebuilt Fernweh homepage with the Chronicle and field guide navigation](docs/images/chronicle.jpg)

## Explore the site

- Follow the Chronicle by topic, browse patch notes or read the 16 field guide entries.
- Explore seven proposed gameplay extensions and the Ascension graphics study. These pages describe design work.
- Open the Armory, choose **Vaelor** or **Aveline**, then select an equipment slot. Both characters are fictional. The browser displays item details using native HTML popovers.
- Visit the gallery to see the illustrations behind the portal.

![Vaelor’s sample character sheet with the Crown of Dusk selected](docs/images/armory.jpg)

Both screenshots come from a local build. The opening banner is separate GitHub artwork.

## Build a copy

Use CPython 3.12 from the repository root. No package installation is required. On Windows, substitute `py -3.12` for `python3` if needed.

```sh
python3 -IB -m unittest discover -s tests -v
python3 -IB tools/public_build.py --origin https://realm.example
```

Replace the example origin with your own HTTPS hostname before release. The builder prints the paths and SHA-256 digests for a static archive, file manifest and example Caddy configuration. [Preview, install and roll back a release](docs/self-hosting.md). Serve only the extracted contents of `public.tar`.

The default build preserves the original presentation. **Running an independent site?** Follow the [branding guide](BRANDING.md) to set your own name, logo and icon with `--brand`. The original files stay intact.

## Where to make changes

| Path | Purpose |
| --- | --- |
| [src/content.py](src/content.py) | Stories, artwork captions, guides and extension notes |
| [src/realm.py](src/realm.py) | Fictional characters, equipment and status rules |
| [src/views.py](src/views.py) | Page layout, navigation and character sheets |
| [src/publication.py](src/publication.py) | Routes, link checks, canonical URLs and sitemap |
| [public](public/) | Local WebP artwork, SVG, CSS, fonts and notices |
| [assets/web.sha256](assets/web.sha256) | Verification record for the illustrations, fonts and notices |
| [tools/public_build.py](tools/public_build.py) | Reproducible static archive builder |
| [tests](tests/) | Publication boundaries, navigation, hosting and release checks |

## What comes next

Our goal is to let a player share a saved character profile in a community discussion. Live equipment updates, forum identities and sign-up are outside this edition. The family realm is closed. This project has no monetization or donation program.

## Preservation and rights

Our [preservation charter](PROJECT-CHARTER.md) commits Curia Regis to independent hosting, reproducible releases and noncommercial stewardship. Forks may use the open materials commercially under their respective licenses.

| What you want to reuse | Terms |
| --- | --- |
| Software, build tools and tests | [Mozilla Public License 2.0](LICENSE) |
| Documentation, original editorial content and eligible illustrations | [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt) · [artwork register](assets/ARTWORK-LICENSE.md) |
| Local fonts | [SIL OFL 1.1 and credits](THIRD_PARTY.md) |
| Names, official graphics and screenshots | [Trademark policy and limited permissions](TRADEMARKS.md) |

See [the licensing guide](LICENSING.md) for attribution and redistribution, [asset provenance](assets/PROVENANCE.md) for illustration sources, and [release notes](CHANGELOG.md) for the original archive checksum. Read the [security guidance](SECURITY.md) before reporting a problem.

Fernweh is an independent [Curia Regis](https://curiaregis.dev/) project, unaffiliated with Blizzard Entertainment.

<img src="docs/images/fernweh-crest.png" width="64" alt="Fernweh compass crest">

*Curia Regis · Knowledge. Creation. Preservation.*
