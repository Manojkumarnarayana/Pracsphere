# Frontend Module Architecture

## Web Module Structure

Feature-heavy modules should use a consistent shape.

Example:

```text
frontend/web/src/modules/office/service-tickets/
├── pages/
├── components/
├── hooks/
├── api/
├── schemas/
├── types/
└── utils/
```

## Responsibilities

### pages/

Route-level composition.

### components/

Feature-specific UI components.

### hooks/

Feature-specific hooks.

### api/

Feature-level API wrappers where generated clients need adaptation.

### schemas/

Client-side schemas primarily for forms/UI parsing.

### types/

Feature UI types that are not canonical backend contracts.

### utils/

Pure feature-specific helpers.

## Shared Components

Reusable shell/UI components belong under:

```text
frontend/web/src/components/
```

Avoid importing feature-specific business behavior into generic components.
