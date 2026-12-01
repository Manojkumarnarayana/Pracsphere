# PracROC Production Sign-Off Checklist

## Mandatory Evidence

- [ ] PR-052 enterprise audit reviewed
- [ ] PR-053 integration/E2E audit reviewed
- [ ] PR-054 API contract audit reviewed
- [ ] PR-055 database integrity audit reviewed
- [ ] PR-056 security/auth audit reviewed
- [ ] PR-057 performance/query audit reviewed
- [ ] PR-058 UX/accessibility audit reviewed
- [ ] PR-059 resilience/DR audit reviewed
- [ ] No unresolved CRITICAL findings
- [ ] No unresolved HIGH findings accepted without explicit waiver
- [ ] Alembic head confirmed
- [ ] Backend import passes
- [ ] OpenAPI generation passes
- [ ] Frontend TypeScript compile passes
- [ ] Focused regression tests pass
- [ ] Backup completed and evidenced
- [ ] Restore test completed in isolated environment
- [ ] RPO/RTO approved
- [ ] Security review approved
- [ ] UAT/release acceptance approved
- [ ] Rollback plan reviewed
- [ ] Production configuration reviewed
- [ ] Monitoring/alerts reviewed
- [ ] Release owner signs off
- [ ] Business/compliance owner signs off

## Important

This checklist is evidence-driven. A checked item should have a real reference, not merely an intention or planned task.
