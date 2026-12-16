"""Data plane use cases (ticket D1-08): chat completions, model aliases, privacy preview.

Every use case fails closed: a missing component, a store error, a policy that cannot be
loaded or any exception in the privacy core ends the request without provider call (before
dispatch) or without answer (after dispatch). Nothing here logs, persists or raises raw text.
"""
