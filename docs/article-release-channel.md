# Runtime article release acquisition

Production article content is selected by the provider-owned `articles-stable.json` asset in the private `ulfbou/content` GitHub Release tagged `articles-stable`.

The website repository does not own or commit the current-public publication ID. Its production workflow resolves the channel at run time, validates the closed descriptor, resolves the exact immutable release and asset IDs, verifies the archive SHA-256 before extraction, safely extracts the ZIP, validates its manifest and package semantics, stages renderer inputs, and invokes the existing article renderer.

## Triggers

- `repository_dispatch` with type `article-release-promoted` performs routine promotion or rollback deployment.
- `workflow_dispatch` repeats acquisition and deployment from the current provider channel, allowing recovery from a missed dispatch.
- a push to `master` deploys website code using the same provider channel.

The dispatch payload is notification only. It is not trusted as publication authority. Every run independently reads the provider channel.

## Determinism

A deployment records the website commit, provider commit, publication ID, immutable release and asset IDs, archive SHA-256, verified package result, and complete Pages artifact SHA-256. A run resolves the channel once and thereafter uses the captured immutable identities. Replaying with the same website commit and unchanged channel consumes the same package bytes.

## Rollback

Rollback is performed in `ulfbou/content` by reassigning `articles-stable.json` to a retained immutable release. The website receives the same dispatch event and runs the same acquisition path. No package is rebuilt and no website commit, PR, or merge is required.

## Secrets

`CONTENT_RELEASE_READ_TOKEN` must be a repository-scoped GitHub App installation token or fine-grained token with read-only access to `ulfbou/content` release metadata and assets. It must not grant routine website source mutation.
