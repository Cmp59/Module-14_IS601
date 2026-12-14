# Module 14 - E2E Test Scenarios Breakdown

## Negative Tests We're Focusing On

### Test 1: Divide by Zero (10 ÷ 0)

**What We're Testing:**
- User attempts to create a calculation: 10 ÷ 0
- System should REJECT this operation
- No calculation should be created in the database

**Expected Behavior - Frontend:**
1. User enters: `a = 10`, `b = 0`, `type = Divide`
2. User clicks "Add Calculation"
3. Validation error appears: "Cannot divide by zero"
4. Form is NOT submitted
5. No success message appears
6. Calculation table does NOT update with new row

**Expected Behavior - API:**
```
POST /calculations
{
  "a": 10,
  "b": 0,
  "type": "Divide"
}

Response: 400 Bad Request
{
  "detail": "Cannot divide by zero"
}
```

**Where Validation Happens:**
1. **Client-side (HTML5 + JavaScript):** 
   - In `calculations.html`, when user selects "Divide" and enters 0
   - `validateDivideByZero()` function triggers
   - Shows error: "Cannot divide by zero"

2. **Server-side (Python Pydantic):**
   - In `app/schemas.py`, `CalculationCreate` model has `@model_validator`
   - Checks: `if self.type == CalculationType.DIVIDE.value and self.b == 0`
   - Raises: `ValueError("Cannot divide by zero")`

**Test Code:**
```python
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
```

---

### Test 2: Unauthorized Access

**What We're Testing:**
- User A creates a calculation
- User B (different account) tries to access User A's calculation
- System should REJECT User B's access
- User B should NOT see the calculation

**Scenario:**
1. **User A** (email: user1@test.com)
   - Logs in
   - Creates calculation: 15 + 5 = 20
   - Gets calculation ID: #42

2. **User B** (email: user2@test.com)
   - Logs in
   - Tries to access calculation #42 (User A's)
   - Should get: 403 Forbidden

**Expected Behavior - Frontend:**
- User B navigates to calculations dashboard
- See only their own calculations (not User A's)
- Cannot view, edit, or delete User A's calculations

**Expected Behavior - API:**
```
GET /calculations/42
Headers: Authorization: Bearer user2_token

Response: 403 Forbidden
{
  "detail": "You do not have permission to view this calculation"
}
```

**Where Authorization Happens:**
1. **Backend - main.py:**
   ```python
   @app.get("/calculations/{id}")
   def get_calculation(id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
       calc = db.query(Calculation).filter(Calculation.id == id).first()
       
       if not calc:
           raise HTTPException(status_code=404, detail="Calculation not found")
       
       # Authorization check
       if calc.user_id != current_user.id:  # <-- THIS IS KEY
           raise HTTPException(status_code=403, detail="You do not have permission to view this calculation")
       
       return calc
   ```

2. **JWT Token Verification:**
   - Each user gets a token with their `user_id` encoded
   - `get_current_user()` dependency extracts this from token
   - Every endpoint checks: does this calculation belong to logged-in user?

**Test Code:**
```python
def test_different_user_cannot_view_calculation(self, authenticated_page):
    """Test that one user cannot view another user's calculations."""
    page, token, email = authenticated_page
    
    # Create a calculation as this user
    page.fill("input#firstNumber", "10")
    page.fill("input#secondNumber", "5")
    page.select_option("select#operationType", "Add")
    page.click("button[type='submit']")
    
    # Get the calculation ID
    first_row = page.locator(".calculations-table tbody tr").first
    calculation_id_text = first_row.locator("td").first.text_content()
    calculation_id = int(calculation_id_text.replace("#", "").strip())
    
    # Create a second user
    second_user_email = f"user2_{uuid.uuid4().hex[:8]}@test.com"
    second_user_password = "SecurePassword456!"
    
    register_response = requests.post(
        f"{BASE_URL}/register",
        json={"email": second_user_email, "password": second_user_password}
    )
    
    second_token = register_response.json().get("access_token")
    
    # Try to access first user's calculation with second user's token
    headers = {"Authorization": f"Bearer {second_token}"}
    access_response = requests.get(
        f"{BASE_URL}/calculations/{calculation_id}",
        headers=headers
    )
    
    # Should be rejected with 403 Forbidden
    assert access_response.status_code == 403
```

---

## How These Tests Validate Security

### Divide by Zero Protection
- **Prevents:** Invalid data entering database
- **Why it matters:** 
  - Invalid calculations = bad data quality
  - Could cause errors downstream
  - Shows proper input validation
  
### Unauthorized Access Protection
- **Prevents:** User A viewing/editing User B's private calculations
- **Why it matters:**
  - Privacy/Security - each user's data is isolated
  - Authorization checks on EVERY endpoint
  - Demonstrates secure multi-tenant system

---

## Running the Tests

### Option 1: Use Playwright E2E Tests
```bash
# Start the app
docker compose up --build

# Run the specific tests
pytest tests/e2e/test_calculations_bread.py::TestCalculationsNegativeDivideByZero -v
pytest tests/e2e/test_calculations_bread.py::TestCalculationsNegativeUnauthorizedAccess -v
```

### Option 2: Use Simple Validation Script
```bash
# Start the app
docker compose up --build

# Run validation script
python test_validation.py
```

---

## Expected Test Output

### Divide by Zero Test
```
✅ User registered
✅ Attempting to create: 10 ÷ 0
✅ Response Status: 400
✅ Divide by zero rejected with 400 Bad Request
✅ Error message mentions division: 'Cannot divide by zero'
```

### Unauthorized Access Test
```
✅ User 1 registered. ID: 1
✅ Calculation created. ID: 42 (15 + 5 = 20)
✅ User 2 registered. ID: 2
✅ User 2 attempting to access User 1's calculation (ID: 42)
✅ Response Status: 403
✅ Access denied with 403 Forbidden
✅ Error message mentions permission: 'You do not have permission to view this calculation'
```

---

## Test Files

**Main Test File:** `tests/e2e/test_calculations_bread.py`
- Contains all 22 E2E tests
- Organized into 6 test classes
- Uses Playwright for browser automation
- Tests both frontend AND API

**Validation Script:** `test_validation.py`
- Standalone script (no Playwright needed)
- Tests core scenarios (divide by zero, unauthorized access)
- Useful for quick validation without full E2E setup

---

## Summary

These tests ensure that:
1. ✅ Invalid operations are rejected
2. ✅ Users can only access their own calculations
3. ✅ Proper HTTP status codes are returned
4. ✅ Error messages are user-friendly
5. ✅ Database integrity is maintained
