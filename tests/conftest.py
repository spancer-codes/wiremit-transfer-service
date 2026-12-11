import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_db
from app.main import app
from app.models import Base, Customer, Recipient


@pytest.fixture
def client():
    # In-memory SQLite keeps tests fast and dependency-free (CI needs no Postgres service).
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as s:
        s.add_all([
            Customer(id=1, full_name="Tendai Moyo", email="t@example.com"),
            Customer(id=2, full_name="Rudo Chikafu", email="r@example.com"),
            Recipient(id=1, customer_id=1, full_name="Grace Moyo"),
            Recipient(id=2, customer_id=2, full_name="Blessing Chikafu"),
        ])
        s.commit()

    def override():
        with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_transfer(client, amount=100, customer=1, recipient=1):
    return client.post("/transfers", json={"customerId": customer, "recipientId": recipient, "amount": amount})
