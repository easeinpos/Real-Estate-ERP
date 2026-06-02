import os

# Seeding hashes many demo passwords on every dispatcher build; use cheap
# hashing for the test suite (production uses the secure default).
os.environ.setdefault("REPS_PBKDF2_ROUNDS", "1")
