# Production Deployment Runbook

## Before Deployment

1. confirm CI green,
2. confirm release ID/version,
3. confirm migration plan,
4. confirm backup/recovery point,
5. confirm rollback target,
6. review known issues.

## Deploy

1. run approved migrations,
2. deploy backend/workers,
3. deploy web,
4. validate configuration,
5. run smoke tests,
6. monitor logs/metrics/errors.

## After Deployment

1. verify health endpoints,
2. verify critical workflows,
3. verify background jobs,
4. verify document/file access,
5. verify error rate/latency,
6. record deployment result.
