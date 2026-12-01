# Mobile Navigation Shell

## Goal

Provide access to PracWorkOS core capabilities without reproducing the desktop shell literally.

## Recommended Mobile Pattern

A mobile implementation may combine:

- top app bar,
- bottom navigation for high-frequency areas,
- workspace switcher,
- drawer/module picker,
- stack navigation for records/details.

## High-Frequency Candidates

Potential bottom-navigation destinations:

- Home
- My Work
- Today
- Inbox
- More

Final choices should be validated against usage.

## Workspace Modules

Large workspace module sets should use:

- section list,
- module picker,
- horizontal scroll tabs for a small subset,
- or a dedicated workspace menu.

## Deep Links

Mobile deep links should resolve to the same canonical records as web where possible.
