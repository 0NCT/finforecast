import pytest
import os
from data.repository import FinanceRepository

@pytest.fixture
def repo(tmp_path):
    db_file = tmp_path / "test.db"
    repo = FinanceRepository(str(db_file))
  
    with repo._get_connection() as conn:
        conn.execute("INSERT INTO users (id, username) VALUES (1, 'testuser')")
        conn.execute("INSERT INTO categories (id, user_id, name, operation_type) VALUES (1, 1, 'Food', 'expense')")
    return repo

def test_add_transaction_success(repo):
    tx_id = repo.add_transaction(1, 1, 'expense', 1000, 'RUB', '2026-12-04')
    assert tx_id is not None
    txs = repo.get_transactions(1)
    assert len(txs) == 1
    assert txs[0]['amount_minor'] == 1000

def test_add_transaction_wrong_category_type(repo):
    with pytest.raises(ValueError, match="Тип операции не совпадает"):
        repo.add_transaction(1, 1, 'income', 1000, 'RUB', '2026-12-04')

def test_add_transaction_empty_result(repo):
    txs = repo.get_transactions(1)
    assert len(txs) == 0
