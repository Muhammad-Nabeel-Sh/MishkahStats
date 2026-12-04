# Governance

## Who decides

Statistics Desktop is currently maintained by its author. The maintainer reviews and
merges pull requests, decides the roadmap and makes releases. As regular contributors
join, they can be invited to become maintainers with merge rights; this document will
then describe how maintainers decide together.

## How decisions are made

Decisions are made in the open, in issues and pull requests. Anyone may propose a
change. For anything larger than a fix, open an issue first so the approach can be
agreed before the work is done.

When a proposal involves a trade-off, these come first, in this order:

1. **Correct results.** A change that makes a number wrong is not accepted, however
   useful it is otherwise. A confirmed wrong result is fixed before new features.
2. **Honest labels.** The output says exactly what was computed, which method and
   which defaults, and how well each analysis is checked (its validation tier).
3. **Reproducibility.** Every result can be reproduced from its saved project or its
   exported code, and the defaults of a release are locked (`RELEASE_DEFAULTS.md`).
4. **Ease of use** for people who are not statisticians.
5. **Breadth:** more analyses.

## Releases

Versions follow semantic versioning. A release changes the locked defaults only on
purpose, and the changelog says which defaults changed. Each release lists its
validation tiers and runs the full test suite on Windows, macOS and Linux.

## Changes to this document

Changes to governance are proposed in a pull request and left open for at least two
weeks for comment.
