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


def test_unauthorized_access():
    """Test unauthorized access to another user's calculation."""
    print("\n" + "="*60)
    print("TEST 2: Unauthorized Access (User can't see other's calculation)")
    print("="*60)
    
    # Create User 1 and their calculation
    user1_email = "user1_access_test@test.com"
    user1_password = "Password123!"
    
    print(f"\n1. Registering User 1: {user1_email}")
    user1_register = requests.post(
        f"{BASE_URL}/register",
        json={"email": user1_email, "password": user1_password}
    )
    
    if user1_register.status_code != 201:
        print(f"❌ User 1 registration failed: {user1_register.text}")
        return False
    
    user1_token = user1_register.json().get("access_token")
    user1_id = user1_register.json().get("user_id")
    print(f"✅ User 1 registered. ID: {user1_id}, Token: {user1_token[:20]}...")
    
    # Create a calculation as User 1
    print(f"\n2. Creating calculation as User 1: 15 + 5 = 20")
    headers1 = {"Authorization": f"Bearer {user1_token}"}
    
    calc_response = requests.post(
        f"{BASE_URL}/calculations",
        json={
            "a": 15,
            "b": 5,
            "type": "Add",
            "user_id": None
        },
        headers=headers1
    )
    
    if calc_response.status_code != 201:
        print(f"❌ Calculation creation failed: {calc_response.text}")
        return False
    
    calculation_id = calc_response.json().get("id")
    print(f"✅ Calculation created. ID: {calculation_id}")
    
    # Create User 2
    user2_email = "user2_access_test@test.com"
    user2_password = "Password456!"
    
    print(f"\n3. Registering User 2: {user2_email}")
    user2_register = requests.post(
        f"{BASE_URL}/register",
        json={"email": user2_email, "password": user2_password}
    )
    
    if user2_register.status_code != 201:
        print(f"❌ User 2 registration failed: {user2_register.text}")
        return False
    
    user2_token = user2_register.json().get("access_token")
    user2_id = user2_register.json().get("user_id")
    print(f"✅ User 2 registered. ID: {user2_id}, Token: {user2_token[:20]}...")
    
    # Try to access User 1's calculation as User 2
    print(f"\n4. User 2 attempting to access User 1's calculation (ID: {calculation_id})")
    headers2 = {"Authorization": f"Bearer {user2_token}"}
    
    access_response = requests.get(
        f"{BASE_URL}/calculations/{calculation_id}",
        headers=headers2
    )
    
    print(f"Response Status: {access_response.status_code}")
    print(f"Response Body: {json.dumps(access_response.json(), indent=2)}")
    
    # Should return 403 Forbidden
    if access_response.status_code == 403:
        print("✅ Access denied with 403 Forbidden")
        detail = access_response.json().get("detail", "")
        if "permission" in detail.lower() or "forbidden" in detail.lower():
            print(f"✅ Error message mentions permission: '{detail}'")
            return True
        else:
            print(f"⚠️  Error message doesn't mention permission: '{detail}'")
            return True
    else:
        print(f"❌ Expected 403, got {access_response.status_code}")
        return False


def main():
    """Run all tests."""
    print("\n" + "#"*60)
    print("# CALCULATION BREAD OPERATIONS - TEST VALIDATION")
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
        "Unauthorized Access": test_unauthorized_access()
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
