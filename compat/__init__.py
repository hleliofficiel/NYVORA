"""Temporary compatibility shim layer (ADR-0003).

Re-exports moved NYVORA units under legacy foundation names so unmigrated
importers keep working during the staged restructure. Deleted unit by
unit at the end of the migration; nothing new may import from here.
"""
