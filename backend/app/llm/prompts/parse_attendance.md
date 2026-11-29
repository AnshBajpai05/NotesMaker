# Task: turn a spoken attendance call into absent student ids

The teacher said something like "All present except Ravi and Meena" (any language). Map every name the
teacher said to the roster by first name (and last name when given). Speech-to-text may misspell names:
match by sound. If the teacher says everyone is present, return no absent ids.

- `absent_ids`: roster ids of absent students only.
- `unmatched_names`: names you heard that match nobody (or match two students equally).
- `confidence`: 0..1 for the whole result. Use < 0.7 if anything was ambiguous.
