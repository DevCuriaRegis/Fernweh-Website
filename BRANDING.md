# Using the Fernweh identity

## Preserve the original edition

Use the default build to reproduce the historical portal for private use or to preserve an unaltered release. Keep the original notices and label an independent archive with its date, version and operator. Follow the [limited identity permission](TRADEMARKS.md).

For the original repository, use the [1800 × 600 banner](docs/images/fernweh-banner.jpg) uncropped and the [transparent crest](docs/images/fernweh-crest.png) sparingly. The [1280 × 640 social image](docs/images/fernweh-social.jpg) is a separate repository preview. Keep the proportions and do not attach badges or slogans to the artwork. The compass star recalls the north star. The bridge and observatory represent a journey across generations.

| Color | Value | Use |
| --- | --- | --- |
| Midnight | `#072331` | Background |
| Ivory | `#F6E9CC` | Text on midnight |
| Emerald | `#159B79` | Decorative accents |
| Antique gold | `#D6A552` | Compass and border details |

Use alternative text that communicates the image’s role. Label screenshots as captures of the website. Keep promotional artwork distinct from screenshots.

## Build an independent edition

Choose a distinct name and supply two WebP files you have the right to use. Place them next to a UTF-8 file called `brand.toml` in a separate folder. A transparent logo and a square icon work best. Use simple filenames without directory components. Each file may be up to 2,000,000 bytes.

```toml
name = "Lantern Vale"
logo = "lantern.webp"
icon = "star.webp"
```

Run from the repository root, adjusting the path to your configuration.

```sh
python3 -IB tools/public_build.py --origin https://realm.example --brand ../identity/brand.toml
```

The builder checks the original media first. It then replaces the masthead crest and medal in the output archive, changes the site name, identifies the adaptation and adds credits at `/legal/` and `/licenses.txt`. Historical stories, project references and original illustration credits remain intact. The build does not edit the original files. The example names are illustrative. No replacement art is bundled.

Before publishing your fork, review the title, favicon, navigation, achievements, policies and editorial text. Replace official GitHub images in your README, social preview and account identity. Capture new screenshots. Document the rights for your replacement images and any additional edits. Supply a working source link for your revision and review the privacy statements against your host’s practices. A custom origin alone does not change the branding.

Use the [self-hosting guide](docs/self-hosting.md) with the actual output directory printed for your build. The historical checksum applies only to the original edition.
