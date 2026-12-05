# Article publication consumer correlation

The `article-release-promoted` dispatch accepts one strict, version-1 identity object. It preserves the canonical lowercase UUIDv4 `correlation_id` and provider-supplied publication, commit, immutable-release, asset, hash, and attempt identities without reinterpretation.

Malformed, stale-schema, mismatched-provider, and replay-invalid attempt values fail before acquisition or deployment. A retry or rerun keeps the same correlation ID and increments `attempt`. The workflow exposes exact correlation in its run name and in the uniquely named `website-deployment-provenance-<publication-id>-<correlation-id>-attempt-<attempt>` artifact. Successful dispatch is not itself completion; the provenance artifact is the durable consumer acknowledgment.

The contract applies only to `repository_dispatch`. Existing `push` and manual operations retain their established behavior and do not claim provider correlation.
