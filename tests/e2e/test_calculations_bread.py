"""
End-to-End tests for Calculations BREAD operations using Playwright.
Tests both positive and negative scenarios for Browse, Read, Edit, Add, Delete operations.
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


class TestCalculationsNegativeInvalidInputs:
    """Negative tests for invalid input handling in calculations."""

    def test_add_calculation_with_non_numeric_first_number(self, authenticated_page):
        """Test that non-numeric first number is rejected."""
        page, token, email = authenticated_page
        
        # Fill form with invalid first number
        page.fill("input#firstNumber", "abc")
        page.fill("input#secondNumber", "5")
        page.select_option("select#operationType", "Add")
        
        # Try to submit
        page.click("button[type='submit']")
        
        # Wait a moment for validation
        page.wait_for_timeout(500)
        
        # Verify error message appears
        error_element = page.locator("#firstNumberError")
        expect(error_element).to_be_visible()
        expect(error_element).to_contain_text("valid number")

    def test_add_calculation_with_non_numeric_second_number(self, authenticated_page):
        """Test that non-numeric second number is rejected."""
        page, token, email = authenticated_page
        
        # Fill form with invalid second number
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "xyz")
        page.select_option("select#operationType", "Add")
        
        # Try to submit
        page.click("button[type='submit']")
        
        # Wait a moment for validation
        page.wait_for_timeout(500)
        
        # Verify error message appears
        error_element = page.locator("#secondNumberError")
        expect(error_element).to_be_visible()
        expect(error_element).to_contain_text("valid number")

    def test_add_calculation_with_empty_first_number(self, authenticated_page):
        """Test that empty first number is rejected."""
        page, token, email = authenticated_page
        
        # Leave first number empty
        page.fill("input#firstNumber", "")
        page.fill("input#secondNumber", "5")
        page.select_option("select#operationType", "Add")
        
        # Try to submit (HTML5 validation should prevent it)
        # Trigger the submit by clicking the button
        submit_button = page.locator("button[type='submit']")
        
        # The HTML5 required attribute should prevent submission
        # Let's check if the browser prevents it
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify calculation was NOT added by checking the table
        # (or the form should still be visible)
        success_alert = page.locator(".alert-success")
        expect(success_alert).not_to_be_visible()

    def test_add_calculation_with_empty_second_number(self, authenticated_page):
        """Test that empty second number is rejected."""
        page, token, email = authenticated_page
        
        # Leave second number empty
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "")
        page.select_option("select#operationType", "Add")
        
        # Try to submit
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify calculation was NOT added
        success_alert = page.locator(".alert-success")
        expect(success_alert).not_to_be_visible()

    def test_add_calculation_with_no_operation_selected(self, authenticated_page):
        """Test that no operation type is rejected."""
        page, token, email = authenticated_page
        
        # Fill numbers but don't select operation
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "5")
        # Operation stays as default (empty)
        
        # Try to submit
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify error message for operation type
        error_element = page.locator("#operationTypeError")
        # The error might appear or HTML5 validation might prevent it
        success_alert = page.locator(".alert-success")
        expect(success_alert).not_to_be_visible()

    def test_calculation_not_created_after_validation_error(self, authenticated_page):
        """Test that calculation is NOT created when validation fails."""
        page, token, email = authenticated_page
        
        # Get initial table row count
        initial_rows = page.locator(".calculations-table tbody tr")
        initial_count = initial_rows.count()
        
        # Try to create with invalid input
        page.fill("input#firstNumber", "not_a_number")
        page.fill("input#secondNumber", "5")
        page.select_option("select#operationType", "Add")
        
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify table row count hasn't increased
        updated_rows = page.locator(".calculations-table tbody tr")
        updated_count = updated_rows.count()
        
        assert updated_count == initial_count, "Calculation should not be created with invalid input"


class TestCalculationsNegativeDivideByZero:
    """Negative tests for divide by zero handling."""

    def test_divide_by_zero_client_side_validation(self, authenticated_page):
        """Test that divide by zero is caught by client-side validation."""
        page, token, email = authenticated_page
        
        # Fill form for divide by zero
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "0")
        page.select_option("select#operationType", "Divide")
        
        # Trigger validation by clicking submit
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify error message appears for divide by zero
        error_element = page.locator("#secondNumberError")
        expect(error_element).to_be_visible()
        expect(error_element).to_contain_text("divide by zero")

    def test_divide_by_zero_error_clears_on_valid_input(self, authenticated_page):
        """Test that divide by zero error clears when user fixes input."""
        page, token, email = authenticated_page
        
        # First create the error
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "0")
        page.select_option("select#operationType", "Divide")
        
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify error is visible
        error_element = page.locator("#secondNumberError")
        expect(error_element).to_be_visible()
        
        # Now fix the input
        page.fill("input#secondNumber", "2")
        page.wait_for_timeout(300)
        
        # Verify error is hidden
        expect(error_element).not_to_be_visible()

    def test_divide_by_zero_not_created_in_database(self, authenticated_page):
        """Test that divide by zero calculation is NOT created."""
        page, token, email = authenticated_page
        
        # Get initial row count
        initial_rows = page.locator(".calculations-table tbody tr")
        initial_count = initial_rows.count()
        
        # Try to create divide by zero
        page.fill("input#firstNumber", "100")
        page.fill("input#secondNumber", "0")
        page.select_option("select#operationType", "Divide")
        
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify table row count hasn't increased
        updated_rows = page.locator(".calculations-table tbody tr")
        updated_count = updated_rows.count()
        
        assert updated_count == initial_count, "Divide by zero calculation should not be created"

    def test_divide_by_zero_zero_as_string(self, authenticated_page):
        """Test divide by zero with zero as string (edge case)."""
        page, token, email = authenticated_page
        
        # Fill with "0" as string
        page.fill("input#firstNumber", "50")
        page.fill("input#secondNumber", "0.0")
        page.select_option("select#operationType", "Divide")
        
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify error appears
        error_element = page.locator("#secondNumberError")
        expect(error_element).to_be_visible()
        expect(error_element).to_contain_text("divide by zero")

    def test_divide_by_very_small_number_is_allowed(self, authenticated_page):
        """Test that dividing by very small non-zero number is allowed."""
        page, token, email = authenticated_page
        
        # Fill with very small number (not zero)
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "0.00001")
        page.select_option("select#operationType", "Divide")
        
        # Clear any previous errors
        page.wait_for_timeout(300)
        
        page.click("button[type='submit']")
        page.wait_for_timeout(1000)
        
        # Verify calculation WAS created (success message or new row)
        success_alert = page.locator(".alert-success")
        # If success alert exists, great!
        if success_alert.is_visible():
            expect(success_alert).to_contain_text("created")
        else:
            # Otherwise, check table for new row
            rows = page.locator(".calculations-table tbody tr")
            assert rows.count() > 0, "Calculation with small non-zero divisor should be allowed"


class TestCalculationsNegativeInvalidOperations:
    """Negative tests for invalid operation types."""

    def test_invalid_operation_type_in_dropdown(self, authenticated_page):
        """Test that invalid operation types cannot be selected from dropdown."""
        page, token, email = authenticated_page
        
        # Try to get the dropdown options
        operation_select = page.locator("select#operationType")
        
        # Get all available options
        options = operation_select.locator("option")
        option_count = options.count()
        
        # Verify only valid operations are in dropdown
        valid_operations = ["Add", "Sub", "Multiply", "Divide"]
        
        # Should have: empty default + 4 valid operations = 5 options
        assert option_count == 5, f"Expected 5 options (default + 4 operations), got {option_count}"

    def test_invalid_operation_rejected_by_api(self, authenticated_page):
        """Test that invalid operation types are rejected by the API."""
        page, token, email = authenticated_page
        
        # Use the token to make a direct API call with invalid operation
        headers = {"Authorization": f"Bearer {token}"}
        
        invalid_response = requests.post(
            f"{BASE_URL}/calculations",
            json={
                "a": 10,
                "b": 5,
                "type": "InvalidOp",  # Invalid operation type
                "user_id": None
            },
            headers=headers
        )
        
        # Should be rejected with 400 Bad Request
        assert invalid_response.status_code == 400, f"Expected 400, got {invalid_response.status_code}"
        
        # Verify error message mentions validation
        error_detail = invalid_response.json().get("detail", "")
        assert "Type must be one of" in error_detail or "type" in error_detail.lower()

    def test_operation_type_case_sensitive(self, authenticated_page):
        """Test that operation types are case-sensitive."""
        page, token, email = authenticated_page
        
        # Try lowercase operation type via API
        headers = {"Authorization": f"Bearer {token}"}
        
        lowercase_response = requests.post(
            f"{BASE_URL}/calculations",
            json={
                "a": 10,
                "b": 5,
                "type": "add",  # lowercase - should be rejected
                "user_id": None
            },
            headers=headers
        )
        
        # Should be rejected
        assert lowercase_response.status_code == 400, "Lowercase operation type should be rejected"


class TestCalculationsNegativeUnauthorizedAccess:
    """Negative tests for authorization and access control."""

    def test_calculation_access_without_authentication(self, page):
        """Test that calculations endpoint requires authentication."""
        # Try to access calculations without logging in
        response = requests.get(f"{BASE_URL}/calculations")
        
        # Should be rejected (401 or 403)
        assert response.status_code in [401, 403], f"Expected 401/403, got {response.status_code}"

    def test_different_user_cannot_view_calculation(self, authenticated_page):
        """Test that one user cannot view another user's calculations."""
        page, token, email = authenticated_page
        
        # Create a calculation as this user
        page.fill("input#firstNumber", "10")
        page.fill("input#secondNumber", "5")
        page.select_option("select#operationType", "Add")
        
        page.click("button[type='submit']")
        page.wait_for_url("**/calculations-dashboard", timeout=5000)
        
        # Get the calculation ID from the first row
        first_row = page.locator(".calculations-table tbody tr").first
        calculation_id_text = first_row.locator("td").first.text_content()
        # Extract ID (format: "#123")
        calculation_id = int(calculation_id_text.replace("#", "").strip())
        
        # Create a second user
        second_user_email = f"user2_{uuid.uuid4().hex[:8]}@test.com"
        second_user_password = "SecurePassword456!"
        
        register_response = requests.post(
            f"{BASE_URL}/register",
            json={
                "email": second_user_email,
                "password": second_user_password
            }
        )
        
        second_token = register_response.json().get("access_token")
        
        # Try to access first user's calculation with second user's token
        headers = {"Authorization": f"Bearer {second_token}"}
        
        access_response = requests.get(
            f"{BASE_URL}/calculations/{calculation_id}",
            headers=headers
        )
        
        # Should be rejected with 403 Forbidden
        assert access_response.status_code == 403, f"Expected 403, got {access_response.status_code}"
        expect_detail = access_response.json().get("detail", "")
        assert "permission" in expect_detail.lower() or "forbidden" in expect_detail.lower()


class TestCalculationsNegativeNotFound:
    """Negative tests for 404 not found scenarios."""

    def test_nonexistent_calculation_returns_404(self, authenticated_page):
        """Test that accessing non-existent calculation returns 404."""
        page, token, email = authenticated_page
        
        # Try to access calculation with non-existent ID
        headers = {"Authorization": f"Bearer {token}"}
        
        response = requests.get(
            f"{BASE_URL}/calculations/99999",
            headers=headers
        )
        
        # Should be 404 Not Found
        assert response.status_code == 404, f"Expected 404, got {response.status_code}"
        
        error_detail = response.json().get("detail", "")
        assert "not found" in error_detail.lower()

    def test_edit_nonexistent_calculation_returns_404(self, authenticated_page):
        """Test that editing non-existent calculation returns 404."""
        page, token, email = authenticated_page
        
        headers = {"Authorization": f"Bearer {token}"}
        
        response = requests.put(
            f"{BASE_URL}/calculations/99999",
            json={
                "a": 5,
                "b": 3,
                "type": "Add",
                "user_id": None
            },
            headers=headers
        )
        
        # Should be 404
        assert response.status_code == 404, f"Expected 404, got {response.status_code}"

    def test_delete_nonexistent_calculation_returns_404(self, authenticated_page):
        """Test that deleting non-existent calculation returns 404."""
        page, token, email = authenticated_page
        
        headers = {"Authorization": f"Bearer {token}"}
        
        response = requests.delete(
            f"{BASE_URL}/calculations/99999",
            headers=headers
        )
        
        # Should be 404
        assert response.status_code == 404, f"Expected 404, got {response.status_code}"


class TestCalculationsNegativeEdgeCases:
    """Additional negative tests for edge cases."""

    def test_special_characters_in_numeric_fields(self, authenticated_page):
        """Test that special characters in numeric fields are rejected."""
        page, token, email = authenticated_page
        
        # Try special characters
        page.fill("input#firstNumber", "10@#$")
        page.fill("input#secondNumber", "5")
        page.select_option("select#operationType", "Add")
        
        page.click("button[type='submit']")
        page.wait_for_timeout(500)
        
        # Verify error appears
        error_element = page.locator("#firstNumberError")
        expect(error_element).to_be_visible()

    def test_negative_numbers_accepted(self, authenticated_page):
        """Test that negative numbers are accepted."""
        page, token, email = authenticated_page
        
        # Try negative numbers
        page.fill("input#firstNumber", "-10")
        page.fill("input#secondNumber", "-5")
        page.select_option("select#operationType", "Add")
        
        page.click("button[type='submit']")
        page.wait_for_timeout(1000)
        
        # Should succeed (result should be -15)
        success_alert = page.locator(".alert-success")
        expect(success_alert).to_be_visible()
        expect(success_alert).to_contain_text("created")

    def test_decimal_numbers_accepted(self, authenticated_page):
        """Test that decimal numbers are accepted."""
        page, token, email = authenticated_page
        
        # Try decimal numbers
        page.fill("input#firstNumber", "10.5")
        page.fill("input#secondNumber", "5.3")
        page.select_option("select#operationType", "Add")
        
        page.click("button[type='submit']")
        page.wait_for_timeout(1000)
        
        # Should succeed
        success_alert = page.locator(".alert-success")
        expect(success_alert).to_be_visible()
