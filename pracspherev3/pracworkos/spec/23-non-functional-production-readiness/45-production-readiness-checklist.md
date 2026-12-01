# Production Readiness Checklist

A production release should confirm:

## Functionality

- [ ] acceptance criteria pass
- [ ] critical workflows pass
- [ ] no known blocker defects

## Security

- [ ] auth/authz tests pass
- [ ] tenant isolation tests pass
- [ ] secret scan passes
- [ ] dependency scan reviewed
- [ ] file/security controls enabled

## Data

- [ ] migrations tested
- [ ] backup current
- [ ] restore process tested
- [ ] destructive changes reviewed

## Performance

- [ ] key endpoint latency acceptable
- [ ] large-list pagination verified
- [ ] critical query indexes verified

## Operations

- [ ] logs active
- [ ] metrics active
- [ ] alerts active
- [ ] runbooks available
- [ ] release ID visible
- [ ] rollback plan ready

## Client

- [ ] web build passes
- [ ] mobile build validation passes
- [ ] responsive checks pass
- [ ] supported browsers checked

## Documentation

- [ ] release notes
- [ ] operational docs updated
- [ ] API docs updated
- [ ] known issues documented.
