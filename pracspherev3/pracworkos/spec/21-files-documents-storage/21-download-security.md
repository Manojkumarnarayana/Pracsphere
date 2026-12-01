# Download Security

## Flow

1. client requests download,
2. backend authorizes Document/version,
3. backend returns stream or short-lived signed URL,
4. access is logged where policy requires.

## Signed URLs

If used, they should:

- expire quickly,
- be scoped to one object,
- avoid revealing internal permanent paths.

## Headers

Use safe content-disposition and content-type handling.

## Acceptance Criteria

- every download is authorized,
- signed URLs are short-lived,
- internal storage keys are hidden,
- sensitive downloads can be audited.
