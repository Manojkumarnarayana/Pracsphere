# Authorization & Tenant-Isolation Testing Guide

For every sensitive endpoint test:

1. authorized user -> allowed,
2. unauthenticated -> denied,
3. authenticated without permission -> denied,
4. same role in different workspace -> denied,
5. guessed foreign record ID -> denied,
6. linked-record access without target permission -> denied,
7. archived/revoked membership behavior -> safe.

These tests should be automated.
