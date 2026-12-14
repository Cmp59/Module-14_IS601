"""
Quick validation script to test divide-by-zero and unauthorized access scenarios.
Run this after starting the app with: docker compose up --build
"""
import requests
import json
import sys

BASE_URL = "http://localhost:8000"

def test_divide_by_zero():
    """Test divide by zero validation."""
    print("\n" + "="*60)
    print("TEST 1: Divide by Zero (10 ÷ 0)")
    print("="*60)
    
    # First, register and login a user
    unique_email = "test_div_zero@test.com"
    password = "TestPassword123!"
    
    print(f"\n1. Registering user: {unique_email}")
    register_response = requests.post(
        f"{BASE_URL}/register",
        json={"email": unique_email, "password": password}
    )
    
    if register_response.status_code != 201:
        print(f"❌ Registration failed: {register_response.text}")
        return False
    
    token = register_response.json().get("access_token")
    print(f"✅ Registration successful. Token: {token[:20]}...")
    
    # Try to create divide by zero calculation
    print(f"\n2. Attempting to create: 10 ÷ 0")
    headers = {"Authorization": f"Bearer {token}"}
    
    response = requests.post(
        f"{BASE_URL}/calculations",
        json={
            "a": 10,
            "b": 0,
            "type": "Divide",
            "user_id": None
        },
        headers=headers
    )
    
    print(f"Response Status: {response.status_code}")
    print(f"Response Body: {json.dumps(response.json(), indent=2)}")
    
    # Should return 400 (validation error)
    if response.status_code == 400:
        print("✅ Divide by zero rejected with 400 Bad Request")
        detail = response.json().get("detail", "")
        if "divide" in detail.lower() or "zero" in detail.lower():
            print(f"✅ Error message mentions division: '{detail}'")
            return True
        else:
            print(f"⚠️  Error message doesn't mention division: '{detail}'")
            return True
    else:
        print(f"❌ Expected 400, got {response.status_code}")
        return False


def test_unauthorized_access_comprehensive():
    """Test comprehensive unauthorized access scenarios."""
    print("\n" + "="*60)
    print("TEST 2: Unauthorized Access - Full Scenario")
    print("="*60)
    
    # ============= USER A SETUP =============
    user_a_email = "userA_auth_test@test.com"
    user_a_password = "PasswordA123!"
    
    print(f"\n--- STEP 1: User A Setup ---")
    print(f"Registering User A: {user_a_email}")
    user_a_register = requests.post(
        f"{BASE_URL}/register",
        json={"email": user_a_email, "password": user_a_password}
    )
    
    if user_a_register.status_code != 201:
        print(f"❌ User A registration failed: {user_a_register.text}")
        return False
    
    user_a_token = user_a_register.json().get("access_token")
    user_a_id = user_a_register.json().get("user_id")
    print(f"✅ User A registered. ID: {user_a_id}")
    
    # Create a calculation as User A
    print(f"\n--- STEP 2: User A Creates Calculation ---")
    print(f"Creating: 15 + 5 = 20")
    headers_a = {"Authorization": f"Bearer {user_a_token}"}
    
    calc_response = requests.post(
        f"{BASE_URL}/calculations",
        json={
            "a": 15,
            "b": 5,
            "type": "Add",
            "user_id": None
        },
        headers=headers_a
    )
    
    if calc_response.status_code != 201:
        print(f"❌ Calculation creation failed: {calc_response.text}")
        return False
    
    calculation_id = calc_response.json().get("id")
    result = calc_response.json().get("result")
    print(f"✅ Calculation created.")
    print(f"   ID: {calculation_id}")
    print(f"   Operation: 15 + 5 = {result}")
    
    # Verify User A CAN view their own calculation
    print(f"\n--- STEP 3: Verify User A Can View Their Own Calculation ---")
    view_response = requests.get(
        f"{BASE_URL}/calculations/{calculation_id}",
        headers=headers_a
    )
    
    if view_response.status_code == 200:
        print(f"✅ User A can view their own calculation (200 OK)")
    else:
        print(f"❌ User A cannot view their own calculation: {view_response.status_code}")
        return False
    
    # ============= USER B SETUP =============
    user_b_email = "userB_auth_test@test.com"
    user_b_password = "PasswordB456!"
    
    print(f"\n--- STEP 4: User B Setup ---")
    print(f"Registering User B: {user_b_email}")
    user_b_register = requests.post(
        f"{BASE_URL}/register",
        json={"email": user_b_email, "password": user_b_password}
    )
    
    if user_b_register.status_code != 201:
        print(f"❌ User B registration failed: {user_b_register.text}")
        return False
    
    user_b_token = user_b_register.json().get("access_token")
    user_b_id = user_b_register.json().get("user_id")
    print(f"✅ User B registered. ID: {user_b_id}")
    
    headers_b = {"Authorization": f"Bearer {user_b_token}"}
    
    # ============= UNAUTHORIZED ACCESS ATTEMPTS =============
    all_passed = True
    
    # TEST 2A: User B tries to VIEW User A's calculation
    print(f"\n--- TEST 2A: User B Tries to VIEW User A's Calculation (ID: {calculation_id}) ---")
    view_attempt = requests.get(
        f"{BASE_URL}/calculations/{calculation_id}",
        headers=headers_b
    )
    
    print(f"Response Status: {view_attempt.status_code}")
    print(f"Response Body: {json.dumps(view_attempt.json(), indent=2)}")
    
    if view_attempt.status_code == 403:
        print("✅ User B denied access with 403 Forbidden")
        detail = view_attempt.json().get("detail", "")
        if "permission" in detail.lower():
            print(f"✅ Error message: '{detail}'")
        else:
            print(f"⚠️  Error message: '{detail}'")
    else:
        print(f"❌ Expected 403, got {view_attempt.status_code}")
        all_passed = False
    
    # TEST 2B: User B tries to EDIT User A's calculation
    print(f"\n--- TEST 2B: User B Tries to EDIT User A's Calculation (ID: {calculation_id}) ---")
    print(f"Attempting to change 15 + 5 to 20 + 3")
    edit_attempt = requests.put(
        f"{BASE_URL}/calculations/{calculation_id}",
        json={
            "a": 20,
            "b": 3,
            "type": "Add",
            "user_id": None
        },
        headers=headers_b
    )
    
    print(f"Response Status: {edit_attempt.status_code}")
    print(f"Response Body: {json.dumps(edit_attempt.json(), indent=2)}")
    
    if edit_attempt.status_code == 403:
        print("✅ User B denied edit with 403 Forbidden")
        detail = edit_attempt.json().get("detail", "")
        if "permission" in detail.lower():
            print(f"✅ Error message: '{detail}'")
        else:
            print(f"⚠️  Error message: '{detail}'")
    else:
        print(f"❌ Expected 403, got {edit_attempt.status_code}")
        all_passed = False
    
    # TEST 2C: User B tries to DELETE User A's calculation
    print(f"\n--- TEST 2C: User B Tries to DELETE User A's Calculation (ID: {calculation_id}) ---")
    delete_attempt = requests.delete(
        f"{BASE_URL}/calculations/{calculation_id}",
        headers=headers_b
    )
    
    print(f"Response Status: {delete_attempt.status_code}")
    if delete_attempt.text:
        print(f"Response Body: {delete_attempt.text}")
    
    if delete_attempt.status_code == 403:
        print("✅ User B denied delete with 403 Forbidden")
        if delete_attempt.text:
            detail = delete_attempt.json().get("detail", "")
            if "permission" in detail.lower():
                print(f"✅ Error message: '{detail}'")
            else:
                print(f"⚠️  Error message: '{detail}'")
    else:
        print(f"❌ Expected 403, got {delete_attempt.status_code}")
        all_passed = False
    
    # TEST 2D: Verify User A's calculation was NOT modified/deleted
    print(f"\n--- TEST 2D: Verify User A's Calculation Remains Intact ---")
    verify_response = requests.get(
        f"{BASE_URL}/calculations/{calculation_id}",
        headers=headers_a
    )
    
    if verify_response.status_code == 200:
        calc_data = verify_response.json()
        if calc_data.get("a") == 15 and calc_data.get("b") == 5 and calc_data.get("result") == 20:
            print("✅ Calculation is unchanged (15 + 5 = 20)")
        else:
            print(f"❌ Calculation was modified: {calc_data}")
            all_passed = False
    else:
        print(f"❌ Cannot verify calculation: {verify_response.status_code}")
        all_passed = False
    
    return all_passed


def test_not_found():
    """Test 404 Not Found scenarios."""
    print("\n" + "="*60)
    print("TEST 3: 404 Not Found Errors")
    print("="*60)
    
    # Register a user
    unique_email = "user_404_test@test.com"
    password = "Password123!"
    
    print(f"\n--- Setup: Create User ---")
    register_response = requests.post(
        f"{BASE_URL}/register",
        json={"email": unique_email, "password": password}
    )
    
    if register_response.status_code != 201:
        print(f"❌ Registration failed: {register_response.text}")
        return False
    
    token = register_response.json().get("access_token")
    headers = {"Authorization": f"Bearer {token}"}
    print(f"✅ User registered")
    
    all_passed = True
    non_existent_id = 99999
    
    # TEST 3A: Try to VIEW non-existent calculation
    print(f"\n--- TEST 3A: Try to VIEW non-existent calculation (ID: {non_existent_id}) ---")
    response = requests.get(
        f"{BASE_URL}/calculations/{non_existent_id}",
        headers=headers
    )
    
    print(f"Response Status: {response.status_code}")
    print(f"Response Body: {json.dumps(response.json(), indent=2)}")
    
    if response.status_code == 404:
        print("✅ View non-existent calculation returns 404 Not Found")
        detail = response.json().get("detail", "")
        if "not found" in detail.lower():
            print(f"✅ Error message: '{detail}'")
        else:
            print(f"⚠️  Error message: '{detail}'")
    else:
        print(f"❌ Expected 404, got {response.status_code}")
        all_passed = False
    
    # TEST 3B: Try to EDIT non-existent calculation
    print(f"\n--- TEST 3B: Try to EDIT non-existent calculation (ID: {non_existent_id}) ---")
    response = requests.put(
        f"{BASE_URL}/calculations/{non_existent_id}",
        json={
            "a": 10,
            "b": 5,
            "type": "Add",
            "user_id": None
        },
        headers=headers
    )
    
    print(f"Response Status: {response.status_code}")
    print(f"Response Body: {json.dumps(response.json(), indent=2)}")
    
    if response.status_code == 404:
        print("✅ Edit non-existent calculation returns 404 Not Found")
        detail = response.json().get("detail", "")
        if "not found" in detail.lower():
            print(f"✅ Error message: '{detail}'")
        else:
            print(f"⚠️  Error message: '{detail}'")
    else:
        print(f"❌ Expected 404, got {response.status_code}")
        all_passed = False
    
    # TEST 3C: Try to DELETE non-existent calculation
    print(f"\n--- TEST 3C: Try to DELETE non-existent calculation (ID: {non_existent_id}) ---")
    response = requests.delete(
        f"{BASE_URL}/calculations/{non_existent_id}",
        headers=headers
    )
    
    print(f"Response Status: {response.status_code}")
    if response.text:
        print(f"Response Body: {response.text}")
    
    if response.status_code == 404:
        print("✅ Delete non-existent calculation returns 404 Not Found")
        if response.text:
            detail = response.json().get("detail", "")
            if "not found" in detail.lower():
                print(f"✅ Error message: '{detail}'")
            else:
                print(f"⚠️  Error message: '{detail}'")
    else:
        print(f"❌ Expected 404, got {response.status_code}")
        all_passed = False
    
    return all_passed


def test_invalid_operation_types():
    """Test invalid operation type validation."""
    print("\n" + "="*60)
    print("TEST 4: Invalid Operation Types")
    print("="*60)
    
    # Register a user
    unique_email = "test_invalid_ops@test.com"
    password = "TestPassword123!"
    
    print(f"\n1. Registering user: {unique_email}")
    register_response = requests.post(
        f"{BASE_URL}/register",
        json={"email": unique_email, "password": password}
    )
    
    if register_response.status_code != 201:
        print(f"❌ Registration failed: {register_response.text}")
        return False
    
    token = register_response.json().get("access_token")
    headers = {"Authorization": f"Bearer {token}"}
    print(f"✅ User registered")
    
    all_passed = True
    
    # Test various invalid operation types
    invalid_operations = [
        ("InvalidOp", "completely invalid"),
        ("add", "lowercase (should be Add)"),
        ("SUBTRACT", "uppercase (should be Sub)"),
        ("Multiply!", "contains special characters"),
        ("", "empty string"),
        ("Addition", "wrong name (not in enum)"),
        ("Power", "not in supported operations")
    ]
    
    print(f"\n--- Testing Invalid Operation Types ---")
    for invalid_type, description in invalid_operations:
        print(f"\n2. Attempting to create calculation with type='{invalid_type}' ({description})")
        response = requests.post(
            f"{BASE_URL}/calculations",
            json={
                "a": 10,
                "b": 5,
                "type": invalid_type,
                "user_id": None
            },
            headers=headers
        )
        
        print(f"   Response Status: {response.status_code}")
        
        if response.status_code == 400:
            print(f"   ✅ Rejected with 400 Bad Request")
            detail = response.json().get("detail", "")
            print(f"   Error: {detail}")
        else:
            print(f"   ❌ Expected 400, got {response.status_code}")
            print(f"   Response: {response.text}")
            all_passed = False
    
    # Test valid operations to make sure they still work
    print(f"\n--- Verifying Valid Operations Still Work ---")
    valid_operations = ["Add", "Sub", "Multiply", "Divide"]
    
    for valid_type in valid_operations:
        # Skip Divide with these operands since we don't want divide by zero
        if valid_type == "Divide":
            a, b = 20, 5
        else:
            a, b = 10, 5
        
        print(f"\n3. Creating valid calculation: {a} {valid_type} {b}")
        response = requests.post(
            f"{BASE_URL}/calculations",
            json={
                "a": a,
                "b": b,
                "type": valid_type,
                "user_id": None
            },
            headers=headers
        )
        
        if response.status_code == 201:
            calc = response.json()
            print(f"   ✅ Created successfully")
            print(f"   ID: {calc.get('id')}, Result: {calc.get('result')}")
        else:
            print(f"   ❌ Failed to create: {response.status_code}")
            print(f"   Response: {response.text}")
            all_passed = False
    
    return all_passed


def test_404_not_found_ui_scenario():
    """Test 404 scenario: Login as user, try to access non-existent calculation."""
    print("\n" + "="*60)
    print("TEST 5: 404 Not Found - User Login & Non-Existent Calculation")
    print("="*60)
    
    # Register a user
    unique_email = "test_404_ui@test.com"
    password = "TestPassword123!"
    
    print(f"\n--- Step 1: User Registers ---")
    print(f"Email: {unique_email}")
    register_response = requests.post(
        f"{BASE_URL}/register",
        json={"email": unique_email, "password": password}
    )
    
    if register_response.status_code != 201:
        print(f"❌ Registration failed: {register_response.text}")
        return False
    
    token = register_response.json().get("access_token")
    user_id = register_response.json().get("user_id")
    headers = {"Authorization": f"Bearer {token}"}
    print(f"✅ User registered successfully (ID: {user_id})")
    
    # Create a valid calculation first
    print(f"\n--- Step 2: Create a Valid Calculation ---")
    calc_response = requests.post(
        f"{BASE_URL}/calculations",
        json={
            "a": 25,
            "b": 5,
            "type": "Add",
            "user_id": None
        },
        headers=headers
    )
    
    if calc_response.status_code != 201:
        print(f"❌ Failed to create calculation: {calc_response.text}")
        return False
    
    valid_calc_id = calc_response.json().get("id")
    print(f"✅ Valid calculation created (ID: {valid_calc_id})")
    
    # Verify user CAN access their own calculation
    print(f"\n--- Step 3: User Accesses Their Own Calculation ---")
    response = requests.get(
        f"{BASE_URL}/calculations/{valid_calc_id}",
        headers=headers
    )
    
    if response.status_code == 200:
        print(f"✅ User can access their calculation (200 OK)")
        print(f"   Data displayed: {response.json()}")
    else:
        print(f"❌ User cannot access their own calculation: {response.status_code}")
        return False
    
    # Now try to access a non-existent calculation
    print(f"\n--- Step 4: User Tries to Access Non-Existent Calculation (ID: 99999) ---")
    response = requests.get(
        f"{BASE_URL}/calculations/99999",
        headers=headers
    )
    
    print(f"Response Status: {response.status_code}")
    print(f"Response Body: {json.dumps(response.json(), indent=2)}")
    
    if response.status_code == 404:
        print(f"✅ 404 Not Found error returned")
        detail = response.json().get("detail", "")
        print(f"✅ Error message: '{detail}'")
        
        # Verify no data is displayed (empty or error response)
        response_json = response.json()
        if "id" not in response_json and "result" not in response_json:
            print(f"✅ No calculation data displayed (only error message)")
        else:
            print(f"⚠️  Response contains calculation data: {response_json}")
    else:
        print(f"❌ Expected 404, got {response.status_code}")
        return False
    
    # Try the other BREAD operations on non-existent ID
    print(f"\n--- Step 5: Try Other Operations on Non-Existent ID ---")
    
    # Try UPDATE (PUT)
    print(f"\nAttempting PUT /calculations/99999...")
    response = requests.put(
        f"{BASE_URL}/calculations/99999",
        json={
            "a": 100,
            "b": 50,
            "type": "Sub",
            "user_id": None
        },
        headers=headers
    )
    
    if response.status_code == 404:
        print(f"✅ PUT also returns 404")
    else:
        print(f"❌ PUT expected 404, got {response.status_code}")
        return False
    
    # Try DELETE
    print(f"\nAttempting DELETE /calculations/99999...")
    response = requests.delete(
        f"{BASE_URL}/calculations/99999",
        headers=headers
    )
    
    if response.status_code == 404:
        print(f"✅ DELETE also returns 404")
    else:
        print(f"❌ DELETE expected 404, got {response.status_code}")
        return False
    
    return True


def main():
    """Run all tests."""
    print("\n" + "#"*60)
    print("# CALCULATION BREAD OPERATIONS - COMPREHENSIVE VALIDATION TESTS")
    print("#"*60)
    
    # Check if server is running
    print("\nChecking if server is running at", BASE_URL)
    try:
        health = requests.get(f"{BASE_URL}/health", timeout=5)
        print(f"✅ Server is running (status: {health.status_code})")
    except requests.exceptions.ConnectionError:
        print("❌ Server is not running. Start it with: docker compose up --build")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error checking server: {e}")
        sys.exit(1)
    
    # Run tests
    results = {
        "Divide by Zero": test_divide_by_zero(),
        "Unauthorized Access (Comprehensive)": test_unauthorized_access_comprehensive(),
        "404 Not Found": test_not_found(),
        "Invalid Operation Types": test_invalid_operation_types(),
        "404 UI Scenario (Login & Access Non-Existent)": test_404_not_found_ui_scenario()
    }
    
    # Summary
    print("\n" + "#"*60)
    print("# TEST SUMMARY")
    print("#"*60)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    total_passed = sum(1 for v in results.values() if v)
    total_tests = len(results)
    
    print(f"\nTotal: {total_passed}/{total_tests} tests passed")
    
    if all(results.values()):
        print("\n🎉 All tests passed!")
        sys.exit(0)
    else:
        print("\n⚠️  Some tests failed")
        sys.exit(1)


if __name__ == "__main__":
    main()

