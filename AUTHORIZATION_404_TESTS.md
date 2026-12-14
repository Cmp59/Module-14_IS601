# Module 14 - Detailed Authorization & 404 Test Walkthrough

## Overview
This document provides a step-by-step breakdown of the three main security tests that verify:
1. **Divide by Zero Prevention** (10 ÷ 0)
2. **Unauthorized Access Control** (User B can't access User A's calculations)
3. **404 Not Found Handling** (Accessing non-existent calculations)

---

## TEST 1: Divide by Zero (10 ÷ 0)

### Scenario
A user attempts to perform an invalid mathematical operation (division by zero).

### Test Flow
```
User A
  └─ Register: test_div_zero@test.com / TestPassword123!
  └─ Create Calculation: 10 ÷ 0
     └─ REJECTED with 400 Bad Request
     └─ Error: "Cannot divide by zero"
```

### API Call
```bash
POST /calculations
Headers: Authorization: Bearer <token>
Body: {
  "a": 10,
  "b": 0,
  "type": "Divide"
}

Response (400 Bad Request):
{
  "detail": "Cannot divide by zero"
}
```

### Why This Matters
- **Data Integrity:** Prevents invalid mathematical operations from being stored
- **User Experience:** Shows clear error message
- **Validation Layers:** 
  - Frontend catches it immediately (before API call)
  - Backend validates it (Pydantic schema)
  - Database never receives invalid data

### Code Location
**Frontend:** `templates/calculations.html`
```javascript
function validateDivideByZero() {
    const type = document.getElementById('operationType').value;
    const b = parseFloat(document.getElementById('secondNumber').value);
    if (type === 'Divide' && b === 0) {
        showError('secondNumberError', 'Cannot divide by zero');
    }
}
```

**Backend:** `app/schemas.py`
```python
@model_validator(mode="after")
def validate_no_divide_by_zero(self) -> "CalculationCreate":
    if self.type == CalculationType.DIVIDE.value and self.b == 0:
        raise ValueError("Cannot divide by zero")
    return self
```

---

## TEST 2: Unauthorized Access (Comprehensive)

### Scenario
User B attempts to view, edit, and delete User A's private calculations.

### Test Flow
```
User A
  ├─ Register: userA_auth_test@test.com / PasswordA123!
  ├─ ID: 1
  │
  └─ Create Calculation: 15 + 5 = 20
     └─ ID: 42
     └─ Stored in database with user_id = 1
     └─ Verify User A CAN view it (200 OK)

User B
  ├─ Register: userB_auth_test@test.com / PasswordB456!
  ├─ ID: 2
  │
  ├─ TEST 2A: Try to VIEW Calculation #42
  │  └─ GET /calculations/42 (with User B's token)
  │  └─ REJECTED (403 Forbidden)
  │  └─ Error: "You do not have permission to view this calculation"
  │
  ├─ TEST 2B: Try to EDIT Calculation #42
  │  └─ PUT /calculations/42 (with User B's token)
  │  └─ Change: 15 + 5 → 20 + 3
  │  └─ REJECTED (403 Forbidden)
  │  └─ Error: "You do not have permission to update this calculation"
  │
  ├─ TEST 2C: Try to DELETE Calculation #42
  │  └─ DELETE /calculations/42 (with User B's token)
  │  └─ REJECTED (403 Forbidden)
  │  └─ Error: "You do not have permission to delete this calculation"
  │
  └─ TEST 2D: Verify calculation unchanged
     └─ Confirm: 15 + 5 = 20 (still intact)
```

### API Calls & Responses

**TEST 2A: VIEW (GET)**
```bash
GET /calculations/42
Headers: Authorization: Bearer <user_b_token>

Response (403 Forbidden):
{
  "detail": "You do not have permission to view this calculation"
}
```

**TEST 2B: EDIT (PUT)**
```bash
PUT /calculations/42
Headers: Authorization: Bearer <user_b_token>
Body: {
  "a": 20,
  "b": 3,
  "type": "Add"
}

Response (403 Forbidden):
{
  "detail": "You do not have permission to update this calculation"
}
```

**TEST 2C: DELETE**
```bash
DELETE /calculations/42
Headers: Authorization: Bearer <user_b_token>

Response (403 Forbidden):
{
  "detail": "You do not have permission to delete this calculation"
}
```

### Why This Matters
- **Privacy:** Each user's data is completely isolated
- **Multi-Tenant Security:** One user cannot access another's data
- **Defense in Depth:** Checks happen at EVERY endpoint
- **Data Protection:** Even with a valid token, users can only access their own data

### Code Location
**Backend:** `main.py` - Every BREAD endpoint has authorization check

```python
@app.get("/calculations/{id}")
def get_calculation(id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")
    
    # Authorization check - THIS IS KEY
    if calc.user_id != current_user.id:  # <-- Only owner can access
        raise HTTPException(status_code=403, detail="You do not have permission to view this calculation")
    
    return calc

@app.put("/calculations/{id}")
def update_calculation(id: int, calc_data: CalculationCreate, 
                      current_user: User = Depends(get_current_user), 
                      db: Session = Depends(get_db)):
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")
    
    if calc.user_id != current_user.id:  # <-- Authorization check
        raise HTTPException(status_code=403, detail="You do not have permission to update this calculation")
    
    # ... update code ...

@app.delete("/calculations/{id}")
def delete_calculation(id: int, current_user: User = Depends(get_current_user), 
                      db: Session = Depends(get_db)):
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")
    
    if calc.user_id != current_user.id:  # <-- Authorization check
        raise HTTPException(status_code=403, detail="You do not have permission to delete this calculation")
    
    # ... delete code ...
```

---

## TEST 3: 404 Not Found

### Scenario
User attempts to access a calculation that doesn't exist.

### Test Flow
```
User
  └─ Register: user_404_test@test.com / Password123!
  │
  ├─ TEST 3A: Try to VIEW non-existent calculation
  │  └─ GET /calculations/99999 (doesn't exist)
  │  └─ REJECTED (404 Not Found)
  │  └─ Error: "Calculation not found"
  │
  ├─ TEST 3B: Try to EDIT non-existent calculation
  │  └─ PUT /calculations/99999 (doesn't exist)
  │  └─ REJECTED (404 Not Found)
  │  └─ Error: "Calculation not found"
  │
  └─ TEST 3C: Try to DELETE non-existent calculation
     └─ DELETE /calculations/99999 (doesn't exist)
     └─ REJECTED (404 Not Found)
     └─ Error: "Calculation not found"
```

### API Calls & Responses

**TEST 3A: VIEW (GET)**
```bash
GET /calculations/99999
Headers: Authorization: Bearer <token>

Response (404 Not Found):
{
  "detail": "Calculation not found"
}
```

**TEST 3B: EDIT (PUT)**
```bash
PUT /calculations/99999
Headers: Authorization: Bearer <token>
Body: {
  "a": 10,
  "b": 5,
  "type": "Add"
}

Response (404 Not Found):
{
  "detail": "Calculation not found"
}
```

**TEST 3C: DELETE**
```bash
DELETE /calculations/99999
Headers: Authorization: Bearer <token>

Response (404 Not Found):
{
  "detail": "Calculation not found"
}
```

### Why This Matters
- **API Consistency:** Proper HTTP status codes
- **User Clarity:** Clear error messages
- **Error Handling:** Graceful failure (not a 500 error)
- **Data Protection:** Doesn't leak information about calculation IDs

### Code Location
**Backend:** `main.py` - Checks existence before authorization

```python
@app.get("/calculations/{id}")
def get_calculation(id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    # Check existence FIRST
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")  # <-- 404
    
    # Then check authorization
    if calc.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not have permission to view this calculation")
    
    return calc
```

**Note:** We check for 404 (not found) BEFORE 403 (not authorized) because:
- If calculation doesn't exist → 404 (it doesn't matter who you are)
- If calculation exists but isn't yours → 403 (it exists, you just can't access it)

---

## HTTP Status Code Summary

| Scenario | Status Code | Meaning |
|----------|-------------|---------|
| Successful operation | **200** | OK - request succeeded |
| Resource created | **201** | Created - new calculation created |
| Invalid input (10 ÷ 0) | **400** | Bad Request - validation failed |
| No authentication token | **401** | Unauthorized - must login |
| Authenticated but no permission | **403** | Forbidden - can't access this resource |
| Calculation doesn't exist | **404** | Not Found - resource doesn't exist |

---

## Running the Tests

### Prerequisites
```bash
# 1. Start the Docker services
docker compose up --build

# 2. Install Python dependencies
pip install requests

# 3. Wait for server to be ready
# Check http://localhost:8000/health
```

### Run Tests
```bash
# Run the validation script
python test_validation.py

# Or run individual Playwright tests
pytest tests/e2e/test_calculations_bread.py::TestCalculationsNegativeDivideByZero -v
pytest tests/e2e/test_calculations_bread.py::TestCalculationsNegativeUnauthorizedAccess -v
pytest tests/e2e/test_calculations_bread.py::TestCalculationsNegativeNotFound -v
```

### Expected Output

```
############################################################
# CALCULATION BREAD OPERATIONS - AUTHORIZATION & 404 TESTS
############################################################

Checking if server is running at http://localhost:8000
✅ Server is running (status: 200)

============================================================
TEST 1: Divide by Zero (10 ÷ 0)
============================================================

1. Registering user: test_div_zero@test.com
✅ Registration successful. Token: eyJ0eXAiOiJKV1Q...

2. Attempting to create: 10 ÷ 0
Response Status: 400
Response Body: {
  "detail": "Cannot divide by zero"
}
✅ Divide by zero rejected with 400 Bad Request
✅ Error message mentions division: 'Cannot divide by zero'

============================================================
TEST 2: Unauthorized Access - Full Scenario
============================================================

--- STEP 1: User A Setup ---
Registering User A: userA_auth_test@test.com
✅ User A registered. ID: 1

--- STEP 2: User A Creates Calculation ---
Creating: 15 + 5 = 20
✅ Calculation created.
   ID: 42
   Operation: 15 + 5 = 20

--- STEP 3: Verify User A Can View Their Own Calculation ---
✅ User A can view their own calculation (200 OK)

--- STEP 4: User B Setup ---
Registering User B: userB_auth_test@test.com
✅ User B registered. ID: 2

--- TEST 2A: User B Tries to VIEW User A's Calculation (ID: 42) ---
Response Status: 403
Response Body: {
  "detail": "You do not have permission to view this calculation"
}
✅ User B denied access with 403 Forbidden
✅ Error message: 'You do not have permission to view this calculation'

--- TEST 2B: User B Tries to EDIT User A's Calculation (ID: 42) ---
Attempting to change 15 + 5 to 20 + 3
Response Status: 403
Response Body: {
  "detail": "You do not have permission to update this calculation"
}
✅ User B denied edit with 403 Forbidden
✅ Error message: 'You do not have permission to update this calculation'

--- TEST 2C: User B Tries to DELETE User A's Calculation (ID: 42) ---
Response Status: 403
✅ User B denied delete with 403 Forbidden
✅ Error message: 'You do not have permission to delete this calculation'

--- TEST 2D: Verify User A's Calculation Remains Intact ---
✅ Calculation is unchanged (15 + 5 = 20)

============================================================
TEST 3: 404 Not Found Errors
============================================================

--- Setup: Create User ---
✅ User registered

--- TEST 3A: Try to VIEW non-existent calculation (ID: 99999) ---
Response Status: 404
Response Body: {
  "detail": "Calculation not found"
}
✅ View non-existent calculation returns 404 Not Found
✅ Error message: 'Calculation not found'

--- TEST 3B: Try to EDIT non-existent calculation (ID: 99999) ---
Response Status: 404
Response Body: {
  "detail": "Calculation not found"
}
✅ Edit non-existent calculation returns 404 Not Found
✅ Error message: 'Calculation not found'

--- TEST 3C: Try to DELETE non-existent calculation (ID: 99999) ---
Response Status: 404
✅ Delete non-existent calculation returns 404 Not Found
✅ Error message: 'Calculation not found'

############################################################
# TEST SUMMARY
############################################################
✅ PASS: Divide by Zero
✅ PASS: Unauthorized Access (Comprehensive)
✅ PASS: 404 Not Found

Total: 3/3 tests passed

🎉 All tests passed!
```

---

## Security Lessons Demonstrated

### 1. Input Validation
- **What:** Never trust user input
- **How:** Validate at EVERY layer (frontend, backend schema, database)
- **Example:** Divide by zero caught at 2 levels (frontend + Pydantic)

### 2. Authentication vs Authorization
- **Authentication:** "Who are you?" (JWT token)
- **Authorization:** "What can you do?" (user_id check)
- **Importance:** Both are needed; having one doesn't mean you have the other

### 3. Data Isolation
- **What:** Each user's data is completely separate
- **How:** Every endpoint checks `calc.user_id == current_user.id`
- **Result:** True multi-tenant security

### 4. Proper HTTP Status Codes
- **400:** Bad input (client's fault, needs to fix input)
- **401:** No authentication (client needs to login)
- **403:** Authenticated but no permission (client can't do this)
- **404:** Resource doesn't exist (might be client's fault, or legitimately doesn't exist)
- **500:** Server error (server's fault)

### 5. Error Messages
- **Clear:** Tell user what went wrong
- **Specific:** "Cannot divide by zero" is better than "Error"
- **Secure:** Don't leak sensitive information

---

## Files Involved

| File | Purpose |
|------|---------|
| `test_validation.py` | Standalone test script (no Playwright needed) |
| `tests/e2e/test_calculations_bread.py` | Full Playwright E2E test suite |
| `main.py` | Backend endpoints with authorization checks |
| `app/schemas.py` | Pydantic validation (divide by zero check) |
| `templates/calculations.html` | Frontend validation and error handling |
| `TEST_SCENARIOS.md` | This comprehensive documentation |
