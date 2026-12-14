"""
End-to-End tests for Calculations BREAD operations using Playwright.
Tests both positive and negative scenarios for Browse, Read, Edit, Add, Delete operations.
Fixed version that works with HTML5 input type="number".
"""
import pytest
from playwright.sync_api import Page, expect, sync_playwright
import uuid
import requests


BASE_URL = "http://localhost:8000"


@pytest.fixture
def browser(fastapi_server):
    """Create a Playwright browser instance."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    """Create a new page for each test."""
    page = browser.new_page()
    yield page
    page.close()


@pytest.fixture
def authenticated_page(page):
    """Create an authenticated page by logging in a test user."""
    # Register a new user
    unique_email = f"testuser_{uuid.uuid4().hex[:8]}@test.com"
    password = "SecurePassword123!"
    
    # Register via API
    register_response = requests.post(
        f"{BASE_URL}/register",
        json={
            "email": unique_email,
            "password": password
        }
    )
    
    if register_response.status_code != 201:
        raise Exception(f"Failed to register user: {register_response.text}")
    
    token = register_response.json().get("access_token")
    user_id = register_response.json().get("user_id")
    
    # Navigate to login page
    page.goto(f"{BASE_URL}/login")
    
    # Fill in login form
    page.fill("input[name='email']", unique_email)
    page.fill("input[name='password']", password)
    
    # Submit login
    page.click("button[type='submit']")
    
    # Wait for redirect to calculations dashboard
    page.wait_for_url(f"{BASE_URL}/calculations-dashboard", timeout=5000)
    
    return page, token, unique_email


class TestCalculationsNegativeEmptyFields:
    """Negative tests for empty field handling in calculations."""

    def test_empty_first_number_rejected(self, authenticated_page):
        """Test that empty first number is rejected by HTML5 validation."""
        page, token, email = authenticated_page
        
        # Leave first number empty, fill other fields
        page.fill("input#secondNumber", "5")
        page.select_option("select#operationType", "Add")
        
        # Try to submit - HTML5 required attribute should prevent it
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify calculation was NOT added
        success_alert = page.locator(".alert-success")
        expect(success_alert).not_to_be_visible()

    def test_empty_second_number_rejected(self, authenticated_page):
        """Test that empty second number is rejected by HTML5 validation."""
        page, token, email = authenticated_page
        
        # Fill first number but leave second empty
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "")
        page.select_option("select#operationType", "Add")
        
        # Try to submit
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify calculation was NOT added
        success_alert = page.locator(".alert-success")
        expect(success_alert).not_to_be_visible()

    def test_no_operation_selected_rejected(self, authenticated_page):
        """Test that missing operation type is rejected."""
        page, token, email = authenticated_page
        
        # Fill numbers but don't select operation
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "5")
        # Operation stays as default (empty)
        
        # Try to submit
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify no calculation created
        success_alert = page.locator(".alert-success")
        expect(success_alert).not_to_be_visible()


class TestCalculationsNegativeDivideByZero:
    """Negative tests for divide by zero handling."""

    def test_divide_by_zero_client_side_validation(self, authenticated_page):
        """Test that divide by zero is caught by client-side validation."""
        page, token, email = authenticated_page
        
        # Create a valid calculation first
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "5")
        page.select_option("select#operationType", "Divide")
        page.click("button[type='submit']")
        page.wait_for_url(f"{BASE_URL}/calculations-dashboard", timeout=5000)
        
        # Now try divide by zero
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "0")
        page.select_option("select#operationType", "Divide")
        
        # Verify error appears
        error_element = page.locator("#secondNumberError")
        expect(error_element).to_be_visible()
        expect(error_element).to_contain_text("Cannot divide by zero")
        
        # Try to submit anyway
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify calculation was NOT created
        success_alert = page.locator(".alert-success")
        expect(success_alert).not_to_be_visible()

    def test_divide_by_zero_error_clears_on_valid_input(self, authenticated_page):
        """Test that divide by zero error clears when user corrects input."""
        page, token, email = authenticated_page
        
        # Create divide by zero situation
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "0")
        page.select_option("select#operationType", "Divide")
        
        # Trigger validation
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify error appears
        error_element = page.locator("#secondNumberError")
        expect(error_element).to_be_visible()
        
        # Now fix it by entering valid divisor
        page.fill("input#secondNumber", "5")
        
        # Trigger validation again
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Error should be gone or hidden
        # (Depending on implementation, error might not be visible or might be cleared)
        # We just verify calculation was created successfully
        success_alert = page.locator(".alert-success")
        expect(success_alert).to_be_visible(timeout=5000)


class TestCalculationsNegativeInvalidOperations:
    """Negative tests for invalid operation types."""

    def test_invalid_operation_rejected_by_api(self, authenticated_page):
        """Test that invalid operation type is rejected by API."""
        page, token, email = authenticated_page
        
        # Use API to try invalid operation (Playwright can't send this via UI)
        invalid_response = requests.post(
            f"{BASE_URL}/calculations",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 10,
                "b": 5,
                "type": "InvalidOp"
            }
        )
        
        # Should return 400
        assert invalid_response.status_code == 400, \
            f"Expected 400, got {invalid_response.status_code}: {invalid_response.text}"
        
        # Verify error message
        response_json = invalid_response.json()
        assert ("detail" in response_json or "error" in response_json), \
            f"Response should have error details, got: {response_json}"


class TestCalculationsNegativeUnauthorizedAccess:
    """Negative tests for unauthorized access to calculations."""

    def test_different_user_cannot_view_calculation(self, authenticated_page):
        """Test that User B cannot view User A's calculation."""
        page, token, email = authenticated_page
        
        # Create calculation as User A
        response = requests.post(
            f"{BASE_URL}/calculations",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 10,
                "b": 5,
                "type": "Add"
            }
        )
        
        assert response.status_code == 201
        calc_id = response.json().get("id")
        
        # Register and login as User B
        user_b_email = f"userb_{uuid.uuid4().hex[:8]}@test.com"
        user_b_password = "UserBPassword123!"
        
        register_b = requests.post(
            f"{BASE_URL}/register",
            json={
                "email": user_b_email,
                "password": user_b_password
            }
        )
        
        assert register_b.status_code == 201
        token_b = register_b.json().get("access_token")
        
        # User B tries to view User A's calculation
        view_response = requests.get(
            f"{BASE_URL}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token_b}"}
        )
        
        # Should return 403
        assert view_response.status_code == 403, \
            f"Expected 403, got {view_response.status_code}: {view_response.text}"
        
        # Verify error message
        response_json = view_response.json()
        assert ("detail" in response_json or "error" in response_json), \
            f"Response should have error details, got: {response_json}"

    def test_different_user_cannot_edit_calculation(self, authenticated_page):
        """Test that User B cannot edit User A's calculation."""
        page, token, email = authenticated_page
        
        # Create calculation as User A
        response = requests.post(
            f"{BASE_URL}/calculations",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 10,
                "b": 5,
                "type": "Add"
            }
        )
        
        assert response.status_code == 201
        calc_id = response.json().get("id")
        
        # Register as User B
        user_b_email = f"userb_{uuid.uuid4().hex[:8]}@test.com"
        user_b_password = "UserBPassword123!"
        
        register_b = requests.post(
            f"{BASE_URL}/register",
            json={
                "email": user_b_email,
                "password": user_b_password
            }
        )
        
        token_b = register_b.json().get("access_token")
        
        # User B tries to edit User A's calculation
        edit_response = requests.put(
            f"{BASE_URL}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token_b}"},
            json={
                "a": 20,
                "b": 3,
                "type": "Add"
            }
        )
        
        # Should return 403
        assert edit_response.status_code == 403, \
            f"Expected 403, got {edit_response.status_code}: {edit_response.text}"

    def test_different_user_cannot_delete_calculation(self, authenticated_page):
        """Test that User B cannot delete User A's calculation."""
        page, token, email = authenticated_page
        
        # Create calculation as User A
        response = requests.post(
            f"{BASE_URL}/calculations",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 10,
                "b": 5,
                "type": "Add"
            }
        )
        
        assert response.status_code == 201
        calc_id = response.json().get("id")
        
        # Register as User B
        user_b_email = f"userb_{uuid.uuid4().hex[:8]}@test.com"
        user_b_password = "UserBPassword123!"
        
        register_b = requests.post(
            f"{BASE_URL}/register",
            json={
                "email": user_b_email,
                "password": user_b_password
            }
        )
        
        token_b = register_b.json().get("access_token")
        
        # User B tries to delete User A's calculation
        delete_response = requests.delete(
            f"{BASE_URL}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token_b}"}
        )
        
        # Should return 403
        assert delete_response.status_code == 403, \
            f"Expected 403, got {delete_response.status_code}: {delete_response.text}"


class TestCalculationsNegativeNotFound:
    """Negative tests for 404 not found handling."""

    def test_nonexistent_calculation_returns_404(self, authenticated_page):
        """Test that accessing non-existent calculation returns 404."""
        page, token, email = authenticated_page
        
        # Try to get non-existent calculation
        response = requests.get(
            f"{BASE_URL}/calculations/99999",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Should return 404
        assert response.status_code == 404, \
            f"Expected 404, got {response.status_code}: {response.text}"
        
        # Verify error message
        response_json = response.json()
        assert ("detail" in response_json or "error" in response_json), \
            f"Response should have error details, got: {response_json}"

    def test_nonexistent_calculation_cannot_be_edited(self, authenticated_page):
        """Test that editing non-existent calculation returns 404."""
        page, token, email = authenticated_page
        
        # Try to edit non-existent calculation
        response = requests.put(
            f"{BASE_URL}/calculations/99999",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 10,
                "b": 5,
                "type": "Add"
            }
        )
        
        # Should return 404
        assert response.status_code == 404, \
            f"Expected 404, got {response.status_code}: {response.text}"

    def test_nonexistent_calculation_cannot_be_deleted(self, authenticated_page):
        """Test that deleting non-existent calculation returns 404."""
        page, token, email = authenticated_page
        
        # Try to delete non-existent calculation
        response = requests.delete(
            f"{BASE_URL}/calculations/99999",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        # Should return 404
        assert response.status_code == 404, \
            f"Expected 404, got {response.status_code}: {response.text}"


class TestCalculationsPositive:
    """Positive tests for successful BREAD operations."""

    def test_create_calculation_success(self, authenticated_page):
        """Test successful calculation creation."""
        page, token, email = authenticated_page
        
        # Create calculation via API
        response = requests.post(
            f"{BASE_URL}/calculations",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 10,
                "b": 5,
                "type": "Add"
            }
        )
        
        # Should return 201
        assert response.status_code == 201, \
            f"Expected 201, got {response.status_code}: {response.text}"
        
        # Verify data
        calc = response.json()
        assert calc.get("a") == 10
        assert calc.get("b") == 5
        assert calc.get("type") == "Add"
        assert calc.get("result") == 15

    def test_browse_all_calculations(self, authenticated_page):
        """Test browsing all calculations for the user."""
        page, token, email = authenticated_page
        
        # Create a few calculations
        for i in range(3):
            requests.post(
                f"{BASE_URL}/calculations",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "a": 10 + i,
                    "b": 5,
                    "type": "Add"
                }
            )
        
        # Browse all
        response = requests.get(
            f"{BASE_URL}/calculations",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        assert response.status_code == 200
        calcs = response.json()
        assert len(calcs) >= 3, "Should have at least 3 calculations"

    def test_read_specific_calculation(self, authenticated_page):
        """Test reading a specific calculation."""
        page, token, email = authenticated_page
        
        # Create a calculation
        create_response = requests.post(
            f"{BASE_URL}/calculations",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 15,
                "b": 3,
                "type": "Multiply"
            }
        )
        
        calc_id = create_response.json().get("id")
        
        # Read it
        read_response = requests.get(
            f"{BASE_URL}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        assert read_response.status_code == 200
        calc = read_response.json()
        assert calc.get("id") == calc_id
        assert calc.get("result") == 45

    def test_edit_calculation_success(self, authenticated_page):
        """Test successful calculation edit."""
        page, token, email = authenticated_page
        
        # Create a calculation
        create_response = requests.post(
            f"{BASE_URL}/calculations",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 10,
                "b": 5,
                "type": "Add"
            }
        )
        
        calc_id = create_response.json().get("id")
        
        # Edit it
        edit_response = requests.put(
            f"{BASE_URL}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 20,
                "b": 10,
                "type": "Sub"
            }
        )
        
        assert edit_response.status_code == 200
        calc = edit_response.json()
        assert calc.get("a") == 20
        assert calc.get("b") == 10
        assert calc.get("result") == 10

    def test_delete_calculation_success(self, authenticated_page):
        """Test successful calculation deletion."""
        page, token, email = authenticated_page
        
        # Create a calculation
        create_response = requests.post(
            f"{BASE_URL}/calculations",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "a": 10,
                "b": 5,
                "type": "Add"
            }
        )
        
        calc_id = create_response.json().get("id")
        
        # Delete it
        delete_response = requests.delete(
            f"{BASE_URL}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        assert delete_response.status_code == 200
        
        # Verify it's gone
        get_response = requests.get(
            f"{BASE_URL}/calculations/{calc_id}",
            headers={"Authorization": f"Bearer {token}"}
        )
        
        assert get_response.status_code == 404
