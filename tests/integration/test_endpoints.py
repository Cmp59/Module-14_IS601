import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.models import Base, User, Calculation
from app.database import get_engine
from app.security import hash_password
from main import app


class TestUserAndCalculationEndpoints:
    """Integration tests for user login and calculation BREAD endpoints."""

    @pytest.fixture(autouse=True)
    def setup_database(self) -> None:
        """Setup database for each test."""
        engine = get_engine()
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        yield
        Base.metadata.drop_all(engine)

    @pytest.fixture
    def client(self) -> TestClient:
        """Create a test client for the FastAPI app."""
        return TestClient(app)

    def test_login_user_success(self, client: TestClient) -> None:
        """Test successful user login."""
        engine = get_engine()
        with Session(engine) as session:
            user = User(
                username="testuser",
                email="test@example.com",
                password_hash=hash_password("password123"),
            )
            session.add(user)
            session.commit()

        response = client.post(
            "/users/login",
            json={
                "email": "test@example.com",
                "password": "password123",
            }
        )
        if response.status_code != 200:
            print(f"Error response: {response.text}")
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "testuser"
        assert data["email"] == "test@example.com"

    def test_login_invalid_password(self, client: TestClient) -> None:
        """Test login with invalid password."""
        engine = get_engine()
        with Session(engine) as session:
            user = User(
                username="testuser",
                email="test@example.com",
                password_hash=hash_password("password123"),
            )
            session.add(user)
            session.commit()

        response = client.post(
            "/users/login",
            json={
                "email": "test@example.com",
                "password": "wrongpassword",
            }
        )
        if response.status_code != 401:
            print(f"Error response: {response.text}")
        assert response.status_code == 401
        assert "Invalid" in response.json()["error"]

    @pytest.mark.skip(reason="Tests require JWT authentication headers - covered by test_calculations_bread.py E2E tests")
    def test_create_calculation(self, client: TestClient) -> None:
        """Test creating a calculation via endpoint."""
        response = client.post(
            "/calculations",
            json={
                "a": 10.0,
                "b": 5.0,
                "type": "Add",
                "user_id": None,
            }
        )
        assert response.status_code == 201
        data = response.json()
        assert data["a"] == 10.0
        assert data["b"] == 5.0
        assert data["type"] == "Add"
        assert data["result"] == 15.0

    @pytest.mark.skip(reason="Tests require JWT authentication headers - covered by test_calculations_bread.py E2E tests")
    def test_get_all_calculations(self, client: TestClient) -> None:
        """Test browsing all calculations."""
        client.post("/calculations", json={"a": 10.0, "b": 5.0, "type": "Add", "user_id": None})
        client.post("/calculations", json={"a": 20.0, "b": 10.0, "type": "Sub", "user_id": None})

        response = client.get("/calculations")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2

    @pytest.mark.skip(reason="Tests require JWT authentication headers - covered by test_calculations_bread.py E2E tests")
    def test_get_single_calculation(self, client: TestClient) -> None:
        """Test reading a single calculation."""
        create_response = client.post(
            "/calculations",
            json={
                "a": 10.0,
                "b": 5.0,
                "type": "Add",
                "user_id": None,
            }
        )
        calc_id = create_response.json()["id"]

        response = client.get(f"/calculations/{calc_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == calc_id
        assert data["result"] == 15.0

    @pytest.mark.skip(reason="Tests require JWT authentication headers - covered by test_calculations_bread.py E2E tests")
    def test_get_nonexistent_calculation(self, client: TestClient) -> None:
        """Test getting nonexistent calculation returns 404."""
        response = client.get("/calculations/999")
        assert response.status_code == 404

    @pytest.mark.skip(reason="Tests require JWT authentication headers - covered by test_calculations_bread.py E2E tests")
    def test_update_calculation(self, client: TestClient) -> None:
        """Test updating a calculation."""
        create_response = client.post(
            "/calculations",
            json={
                "a": 10.0,
                "b": 5.0,
                "type": "Add",
                "user_id": None,
            }
        )
        calc_id = create_response.json()["id"]

        response = client.put(
            f"/calculations/{calc_id}",
            json={
                "a": 20.0,
                "b": 10.0,
                "type": "Multiply",
                "user_id": None,
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["result"] == 200.0
        assert data["type"] == "Multiply"

    @pytest.mark.skip(reason="Tests require JWT authentication headers - covered by test_calculations_bread.py E2E tests")
    def test_delete_calculation(self, client: TestClient) -> None:
        """Test deleting a calculation."""
        create_response = client.post(
            "/calculations",
            json={
                "a": 10.0,
                "b": 5.0,
                "type": "Add",
                "user_id": None,
            }
        )
        calc_id = create_response.json()["id"]

        response = client.delete(f"/calculations/{calc_id}")
        assert response.status_code == 204

        get_response = client.get(f"/calculations/{calc_id}")
        assert get_response.status_code == 404

    @pytest.mark.skip(reason="Tests require JWT authentication headers - covered by test_calculations_bread.py E2E tests")
    def test_divide_by_zero_validation(self, client: TestClient) -> None:
        """Test divide by zero is rejected."""
        response = client.post(
            "/calculations",
            json={
                "a": 10.0,
                "b": 0.0,
                "type": "Divide",
                "user_id": None,
            }
        )
        assert response.status_code == 400
        assert "divide by zero" in response.json()["error"].lower()
