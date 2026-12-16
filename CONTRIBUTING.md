# Contributing to Fernweh

Start with a small, reproducible change. Before proposing a new feature, explain who will use it and whether the site will still work on an independent static host.

## Contribution terms

By submitting a contribution for inclusion, you confirm that you can offer it under the [applicable project terms](LICENSING.md). Software contributions use MPL-2.0. Original documentation, editorial text and open illustrations use CC BY-SA 4.0. Retain prior attribution, identify changes and disclose any third-party terms. Contributors retain their rights. No copyright assignment is requested.

For artwork, record provenance, including generation tools and human edits where relevant. Discuss proposed identity graphics with the owner before submission. Follow the [trademark policy](TRADEMARKS.md) and use [independent branding](BRANDING.md) for public forks. Our [charter](PROJECT-CHARTER.md) explains how Curia Regis maintains the project.

## Local workflow

1. Work on a topic branch in an ordinary user account. Keep generated releases outside Git.
2. Follow the [build and preview guide](docs/self-hosting.md). Reproduce the issue with fictional data and write a test that covers the behavior.
3. For a Chronicle entry, add a Story in [content.py](src/content.py) with a unique lowercase slug, an ISO date, an existing category and illustration key. Keep newest entries first. The homepage shows five. Treat source content as trusted code and review escaping.
4. For a visual change, check keyboard navigation, mobile layout, alt text and popovers. Include a local screenshot free of private browser details. For new media, include the creator, source, permission, changes and digest.
5. Run the tests and build from the README. Inspect the generated file manifest. The historical digest and page count are intentional regression checks. Explain and review any baseline update alongside the rendered differences.
6. Update [the changelog](CHANGELOG.md). Inspect `git diff --cached` and run `git diff --cached --check`. Describe the change, tests, remaining limitations and rollback plan in your pull request.

Keep the public edition read-only. Avoid tracking, payments, remote fonts, game files, copied interface art and production dependencies. Never include player records, connection details, database exports or real credentials. Follow [security reporting guidance](SECURITY.md) if you encounter sensitive material.
