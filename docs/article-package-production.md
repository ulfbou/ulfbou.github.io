# Production article package consumption

`ulfbou/content` owns canonical article meaning, the provider-owned `articles-stable`
channel, and immutable private GitHub Releases. This repository owns runtime channel
resolution, package acquisition, validation, rendering, deployment, and consumer
provenance. The fixture under `tools/article-package/parity/` proves compatibility
only and is never production authority.

## Runtime stable-channel acquisition

Production deployment resolves the `articles-stable` release at runtime, downloads
and validates `articles-stable.json`, then acquires exactly the immutable release and
asset selected by that descriptor. There is no committed or manually maintained
production-release pin.

The stable-channel descriptor binds the provider repository and commit, publication
ID, immutable release ID and tag, asset ID and filename, archive SHA-256, contract
version, product, and sorted expected slugs. The consumer rejects malformed channel
descriptors, release or asset substitution, digest mismatch, unsafe archives,
unsupported package contracts, and disagreement between the verified package and the
channel descriptor.

The private-repository credential is exposed only as `GH_TOKEN` to the acquisition
step. It needs read-only access to releases in `ulfbou/content`. It must not reach fork
pull requests, generated pages, logs, or artifacts. Pull requests continue to use the
committed parity fixture; trusted production deployment performs runtime acquisition.

## Acquisition

```bash
GH_TOKEN=... python tools/article-package/acquire.py \
  --output .article-package/validated
```

The command resolves the provider-owned stable channel, verifies the selected
immutable release and exact asset identity, verifies the archive SHA-256 before
extraction, rejects unsafe, duplicate, and symbolic-link members, and invokes the
consumer package validator. Acquisition is failure-atomic: an incomplete stage is
removed and no requested output is presented as valid.

The deployment workflow stages only verified renderer inputs, builds and tests the
site, records consumer deployment provenance, and deploys the resulting Pages
artifact. Provider lifecycle, approval, release construction, and stable-channel
assignment remain outside this repository.
