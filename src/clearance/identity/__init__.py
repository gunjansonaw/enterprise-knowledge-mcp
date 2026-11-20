"""Login and JWTs for the seeded personas (Day 2).

Tokens carry user ID, roles and groups. Every other module reads identity from a verified
token, never from request bodies or tool arguments.
"""
