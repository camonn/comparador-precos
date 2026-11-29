import os

# Os testes usam um banco SQLite próprio, separado do banco real.
os.environ["DATABASE_URL"] = "sqlite:///./teste.db"
