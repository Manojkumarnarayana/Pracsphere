# Notification Architecture

## Flow

```text
Source Event
   |
   v
Notification Rule
   |
   v
Notification Record
   |
   +--> In-App
   +--> Push
   +--> Email
```

## User Preferences

Delivery checks:

- notification type,
- channel settings,
- quiet hours,
- digest mode,
- mandatory delivery rules.

## Sensitive Content

External channels receive reduced content where needed.

Deep links resolve the full authorized record inside PracWorkOS.
