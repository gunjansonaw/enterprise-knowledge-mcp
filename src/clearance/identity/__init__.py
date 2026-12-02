"""Login and JWTs for the seeded personas.

Tokens carry the username, role and team. Every other module reads identity from a verified
token through `get_caller`, never from request bodies or tool arguments.
"""

from clearance.identity.deps import get_caller
from clearance.identity.tokens import Claims, InvalidToken, issue_token, verify_token

__all__ = ["Claims", "InvalidToken", "get_caller", "issue_token", "verify_token"]
