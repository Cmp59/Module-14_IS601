# Module 14 - 404 & Invalid Operation Tests

## Overview
This document explains two additional test scenarios that ensure robust error handling and input validation:

1. **Test 4: Invalid Operation Types** - Validates that only valid operation types are accepted
2. **Test 5: 404 Not Found UI Scenario** - Tests the full user workflow when accessing non-existent calculations

---

## TEST 4: Invalid Operation Types

### Scenario
A user attempts to create calculations with invalid operation types. The system must reject them and show appropriate error messages.

### Test Flow
```
User
  ├─ Register: test_invalid_ops@test.com
  │
  ├─ TEST 4A: Try InvalidOp (completely invalid)
  │  └─ POST /calculations with type="InvalidOp"
  │  └─ REJECTED (400 Bad Request)
  │  └─ Error: "Input should be 'Add', 'Sub', 'Multiply' or 'Divide'"
  │
  ├─ TEST 4B: Try "add" (lowercase - case sensitive)
  │  └─ POST /calculations with type="add"
  │  └─ REJECTED (400 Bad Request)
  │  └─ Error: enum validation fails
  │
  ├─ TEST 4C: Try "SUBTRACT" (uppercase version)
  │  └─ POST /calculations with type="SUBTRACT"
  │  └─ REJECTED (400 Bad Request)
  │
  ├─ TEST 4D: Try "Multiply!" (with special characters)
  │  └─ POST /calculations with type="Multiply!"
  │  └─ REJECTED (400 Bad Request)
  │
  ├─ TEST 4E: Try "" (empty string)
  │  └─ POST /calculations with type=""
  │  └─ REJECTED (400 Bad Request)
  │
  ├─ TEST 4F: Try "Addition" (wrong name)
  │  └─ POST /calculations with type="Addition"
  │  └─ REJECTED (400 Bad Request)
  │  └─ Error: not in enum (should be "Add")
  │
  ├─ TEST 4G: Try "Power" (not supported)
  │  └─ POST /calculations with type="Power"
  │  └─ REJECTED (400 Bad Request)
  │
  └─ TEST 4H-K: Verify Valid Operations Still Work
     ├─ Create: 10 + 5 = 15 ✅ (201 Created)
     ├─ Create: 10 - 5 = 5 ✅ (201 Created)
     ├─ Create: 10 × 5 = 50 ✅ (201 Created)
     └─ Create: 20 ÷ 5 = 4 ✅ (201 Created)
```

### API Calls & Responses

**Invalid Operation Type: "InvalidOp"**
```bash
POST /calculations
Headers: Authorization: Bearer <token>
Body: {
  "a": 10,
  "b": 5,
  "type": "InvalidOp"
}

Response (400 Bad Request):
{
  "detail": [
    {
      "type": "enum",
      "loc": ["body", "type"],
      "msg": "Input should be 'Add', 'Sub', 'Multiply' or 'Divide'",
      "input": "InvalidOp"
    }
  ]
}
```

**Valid Operation Type: "Add"**
```bash
POST /calculations
Headers: Authorization: Bearer <token>
Body: {
  "a": 10,
  "b": 5,
  "type": "Add"
}

Response (201 Created):
{
  "id": 1,
  "a": 10,
  "b": 5,
  "type": "Add",
  "result": 15,
  "user_id": 1,
  "created_at": "2026-12-13T21:18:12.000000",
  "updated_at": "2026-12-13T21:18:12.000000"
}
```

### Why This Matters

**Data Integrity**
- Prevents invalid data from reaching the database
- Ensures all stored calculations have valid operations

**API Consistency**
- Enum validation ensures strict type checking
- Case-sensitive matching prevents typos from silently failing

**User Experience**
- Clear error messages show which values are accepted
- Users know exactly what went wrong

**Security**
- Rejects potentially malicious input (special characters, SQL-like strings)
- Prevents injection attacks through operation type field

### Code Location

**Backend - Pydantic Schema:** `app/schemas.py`
```python
from enum import Enum
from pydantic import BaseModel

class CalculationType(str, Enum):
    ADD = "Add"
    SUB = "Sub"
    MULTIPLY = "Multiply"
    DIVIDE = "Divide"

class CalculationCreate(BaseModel):
    a: float
    b: float
    type: CalculationType  # <-- This enforces the enum
    
    @model_validator(mode="after")
    def validate_no_divide_by_zero(self) -> "CalculationCreate":
        if self.type == CalculationType.DIVIDE.value and self.b == 0:
            raise ValueError("Cannot divide by zero")
        return self
```

**Frontend Validation:** `templates/calculations.html`
```javascript
function validateOperationType() {
    const type = document.getElementById('operationType').value;
    const validTypes = ['Add', 'Sub', 'Multiply', 'Divide'];
    
    if (!validTypes.includes(type)) {
        showError('operationTypeError', 'Invalid operation type. Must be Add, Sub, Multiply, or Divide');
        return false;
    }
    return true;
}
```

---

## TEST 5: 404 Not Found - User Login & Non-Existent Calculation

### Scenario
A logged-in user attempts to access, update, and delete a calculation that doesn't exist in the database.

### Test Flow
```
User
  ├─ STEP 1: Register
  │  └─ Email: test_404_ui@test.com
  │  └─ Password: TestPassword123!
  │  └─ User ID: 1
  │  └─ Token obtained
  │
  ├─ STEP 2: Create a Valid Calculation
  │  └─ 25 + 5 = 30
  │  └─ Calculation ID: 42
  │  └─ Stored in database
  │
  ├─ STEP 3: Access Own Calculation (Success)
  │  └─ GET /calculations/42
  │  └─ 200 OK
  │  └─ Data displayed: { id: 42, a: 25, b: 5, result: 30, ... }
  │  └─ ✅ User CAN see their own calculations
  │
  ├─ STEP 4: Try to Access Non-Existent Calculation (99999)
  │  └─ GET /calculations/99999
  │  └─ 404 Not Found
  │  └─ Error: "Calculation not found"
  │  └─ No calculation data displayed (only error)
  │  └─ ✅ Proper error response
  │
  ├─ STEP 5A: Try to UPDATE Non-Existent Calculation
  │  └─ PUT /calculations/99999
  │  └─ 404 Not Found
  │  └─ ✅ Consistent error handling
  │
  └─ STEP 5B: Try to DELETE Non-Existent Calculation
     └─ DELETE /calculations/99999
     └─ 404 Not Found
     └─ ✅ Consistent error handling
```

### API Calls & Responses

**STEP 3: Access Existing Calculation (200 OK)**
```bash
GET /calculations/42
Headers: Authorization: Bearer <token>

Response (200 OK):
{
  "id": 42,
  "a": 25,
  "b": 5,
  "type": "Add",
  "result": 30,
  "user_id": 1,
  "created_at": "2026-12-13T21:00:00",
  "updated_at": "2026-12-13T21:00:00"
}
```

**STEP 4: Access Non-Existent Calculation (404 Not Found)**
```bash
GET /calculations/99999
Headers: Authorization: Bearer <token>

Response (404 Not Found):
{
  "detail": "Calculation not found"
}
```

**STEP 5A: Try to Update Non-Existent Calculation (404 Not Found)**
```bash
PUT /calculations/99999
Headers: Authorization: Bearer <token>
Body: {
  "a": 100,
  "b": 50,
  "type": "Sub"
}

Response (404 Not Found):
{
  "detail": "Calculation not found"
}
```

**STEP 5B: Try to Delete Non-Existent Calculation (404 Not Found)**
```bash
DELETE /calculations/99999
Headers: Authorization: Bearer <token>

Response (404 Not Found):
{
  "detail": "Calculation not found"
}
```

### Why This Matters

**User Experience**
- Clear "Calculation not found" message
- No data confusion (error response doesn't include calculation fields)
- Consistent 404 across all BREAD operations (GET, PUT, DELETE)

**Debugging**
- When testing, users know their query was rejected due to ID not existing
- Helps identify typos or stale IDs

**Data Security**
- Doesn't leak whether a calculation ever existed (consistent 404)
- Doesn't return partial data
- Treats missing calculations the same way for all operations

**API Robustness**
- Graceful failure (404 instead of 500 error)
- Proper HTTP semantics (404 = "Not Found", not "Internal Server Error")

### Code Location

**Backend:** `main.py` - All BREAD endpoints check for 404 first

```python
@app.get("/calculations/{id}")
def get_calculation(id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Check if calculation exists FIRST (before authorization)
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    if not calc:
        # Return 404 for non-existent calculation
        raise HTTPException(status_code=404, detail="Calculation not found")
    
    # Then check authorization
    if calc.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not have permission to view this calculation")
    
    return calc

@app.put("/calculations/{id}")
def update_calculation(id: int, calc_data: CalculationCreate, 
                      current_user: User = Depends(get_current_user), 
                      db: Session = Depends(get_db)):
    # Same pattern: check existence first
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")
    
    if calc.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not have permission to update this calculation")
    
    # ... update logic ...

@app.delete("/calculations/{id}")
def delete_calculation(id: int, current_user: User = Depends(get_current_user), 
                      db: Session = Depends(get_db)):
    # Check existence
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")
    
    if calc.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not have permission to delete this calculation")
    
    # ... delete logic ...
```

**Key Pattern: Check 404 Before 403**
- If calculation doesn't exist → return 404 immediately
- If calculation exists but user can't access → return 403
- This order matters for consistency and security

---

## Running These Tests

### Prerequisites
```bash
# 1. Start the Docker services
docker compose up --build

# 2. Install Python dependencies
pip install requests pytest

# 3. Wait for server to be ready
# Check http://localhost:8000/health
```

### Run Tests
```bash
# Run all 5 validation tests
python test_validation.py

# Or run specific test
python test_validation.py  # Runs all via main()
```

### Expected Output

```
############################################################
# CALCULATION BREAD OPERATIONS - COMPREHENSIVE VALIDATION TESTS
############################################################

Checking if server is running at http://localhost:8000
✅ Server is running (status: 200)

============================================================
TEST 4: Invalid Operation Types
============================================================

1. Registering user: test_invalid_ops@test.com
✅ User registered

--- Testing Invalid Operation Types ---

2. Attempting to create calculation with type='InvalidOp' (completely invalid)
   Response Status: 400
   ✅ Rejected with 400 Bad Request
   Error: Input should be 'Add', 'Sub', 'Multiply' or 'Divide'

2. Attempting to create calculation with type='add' (lowercase (should be Add))
   Response Status: 400
   ✅ Rejected with 400 Bad Request
   Error: Input should be 'Add', 'Sub', 'Multiply' or 'Divide'

[... more invalid types ...]

--- Verifying Valid Operations Still Work ---

3. Creating valid calculation: 10 Add 5
   ✅ Created successfully
   ID: 1, Result: 15

3. Creating valid calculation: 10 Sub 5
   ✅ Created successfully
   ID: 2, Result: 5

3. Creating valid calculation: 10 Multiply 5
   ✅ Created successfully
   ID: 3, Result: 50

3. Creating valid calculation: 20 Divide 5
   ✅ Created successfully
   ID: 4, Result: 4.0

============================================================
TEST 5: 404 Not Found - User Login & Non-Existent Calculation
============================================================

--- Step 1: User Registers ---
Email: test_404_ui@test.com
✅ User registered successfully (ID: 1)

--- Step 2: Create a Valid Calculation ---
✅ Valid calculation created (ID: 42)

--- Step 3: User Accesses Their Own Calculation ---
✅ User can access their calculation (200 OK)
   Data displayed: {'id': 42, 'a': 25, 'b': 5, 'type': 'Add', 'result': 30, ...}

--- Step 4: User Tries to Access Non-Existent Calculation (ID: 99999) ---
Response Status: 404
Response Body: {
  "detail": "Calculation not found"
}
✅ 404 Not Found error returned
✅ Error message: 'Calculation not found'
✅ No calculation data displayed (only error message)

--- Step 5: Try Other Operations on Non-Existent ID ---

Attempting PUT /calculations/99999...
✅ PUT also returns 404

Attempting DELETE /calculations/99999...
✅ DELETE also returns 404

############################################################
# TEST SUMMARY
############################################################
✅ PASS: Divide by Zero
✅ PASS: Unauthorized Access (Comprehensive)
✅ PASS: 404 Not Found
✅ PASS: Invalid Operation Types
✅ PASS: 404 UI Scenario (Login & Access Non-Existent)

Total: 5/5 tests passed

🎉 All tests passed!
```

---

## HTTP Status Codes Reference

| Scenario | Status | Meaning |
|----------|--------|---------|
| Successful read | **200** | OK - resource found and returned |
| Resource created | **201** | Created - new calculation created |
| Invalid operation type | **400** | Bad Request - validation failed |
| Invalid divide by zero | **400** | Bad Request - business logic violation |
| No authentication | **401** | Unauthorized - must login |
| No permission | **403** | Forbidden - can't access this resource |
| **Resource doesn't exist** | **404** | Not Found - calculation ID not in database |
| Server error | **500** | Internal Server Error |

---

## Edge Cases Tested

### Invalid Operation Types
✅ Completely unknown: "InvalidOp"
✅ Case sensitivity: "add" vs "Add"
✅ Similar but wrong: "SUBTRACT" vs "Sub"
✅ Special characters: "Multiply!"
✅ Empty string: ""
✅ Wrong name: "Addition" (correct is "Add")
✅ Not in supported set: "Power"

### Valid Operations After Invalid
✅ All 4 valid operations still work after rejecting invalid ones
✅ No side effects from validation errors

### 404 Consistency
✅ GET /calculations/99999 → 404
✅ PUT /calculations/99999 → 404
✅ DELETE /calculations/99999 → 404
✅ All return same error message format

### Authorization vs 404
✅ Existing calc but wrong user → 403 Forbidden
✅ Non-existent calc → 404 Not Found
✅ Proper precedence (404 checked before 403)

---

## Files Involved

| File | Purpose |
|------|---------|
| `test_validation.py` | Contains all 5 test functions |
| `main.py` | Backend with 404 checks and enum validation |
| `app/schemas.py` | Pydantic CalculationType enum |
| `templates/calculations.html` | Frontend validation for operation types |
| `404_AND_INVALID_OPS_TESTS.md` | This comprehensive documentation |
