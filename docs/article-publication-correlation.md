# Article publication consumer correlation

The `article-release-promoted` dispatch uses `client_payload` with exactly one property, `identity`; that object contains the 11 required version-1 identity fields. The consumer rejects missing or extra envelope properties and malformed identity objects, then preserves the canonical lowercase UUIDv4 `correlation_id` and provider-supplied publication, commit, immutable-release, asset, hash, and attempt identities without reinterpretation.

Malformed, stale-schema, mismatched-provider, and replay-invalid attempt values fail before acquisition or deployment. A retry or rerun keeps the same correlation ID and increments `attempt`. The workflow exposes exact correlation in its run name and in the uniquely named `website-deployment-provenance-<publication-id>-<correlation-id>-attempt-<attempt>` artifact. Successful dispatch is not itself completion; the provenance artifact is the durable consumer acknowledgment.

The contract applies only to `repository_dispatch`. Existing `push` and manual operations retain their established behavior and do not claim provider correlation.

The dedicated `article-release-correlation-proof` event is non-production and accepts only `attempt` 1. It resolves the explicitly named immutable release, package asset, and promotion metadata asset without reading `articles-stable`; independently verifies publication ID, provider commit, package filename, package SHA-256, release source, IDs, and package validity; and always uploads correlation-keyed success or failure evidence. It never constructs or uploads a Pages artifact, enters the `github-pages` environment, or deploys the site.
