#!/usr/bin/env python3
"""
CRM LIRAH - Backend API Testing
Tests all backend endpoints and functionality
"""
import requests
import sys
import json
from datetime import datetime

class CRMLIRAHTester:
    def __init__(self, base_url="https://app-refactor-17.preview.emergentagent.com"):
        self.base_url = base_url
        self.token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.failed_tests = []

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        
        if self.token:
            test_headers['Authorization'] = f'Bearer {self.token}'
        
        if headers:
            test_headers.update(headers)

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers, timeout=10)
            elif method == 'PATCH':
                response = requests.patch(url, json=data, headers=test_headers, timeout=10)
            elif method == 'DELETE':
                response = requests.delete(url, headers=test_headers, timeout=10)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
                except:
                    print(f"   Response: {response.text[:200]}...")
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                print(f"   Response: {response.text[:500]}")
                self.failed_tests.append({
                    'name': name,
                    'expected': expected_status,
                    'actual': response.status_code,
                    'response': response.text[:500]
                })

            return success, response.json() if response.headers.get('content-type', '').startswith('application/json') else response.text

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            self.failed_tests.append({
                'name': name,
                'error': str(e)
            })
            return False, {}

    def test_health(self):
        """Test health endpoint"""
        success, response = self.run_test(
            "Health Check",
            "GET",
            "api/health",
            200
        )
        return success

    def test_root(self):
        """Test root API endpoint"""
        success, response = self.run_test(
            "Root API Info",
            "GET",
            "api",
            200
        )
        return success

    def test_login(self, username="admin", password="admin123"):
        """Test login and get token"""
        success, response = self.run_test(
            "Login",
            "POST",
            "api/v1/auth/login",
            200,
            data={"username": username, "password": password}
        )
        if success and isinstance(response, dict) and 'token' in response:
            self.token = response['token']
            print(f"   Token obtained: {self.token[:20]}...")
            return True
        return False

    def test_get_me(self):
        """Test get current user info"""
        if not self.token:
            print("❌ No token available for /me test")
            return False
            
        success, response = self.run_test(
            "Get Current User (/me)",
            "GET",
            "api/v1/auth/me",
            200
        )
        return success

    def test_list_users(self):
        """Test list users (admin/directeur only)"""
        if not self.token:
            print("❌ No token available for users list test")
            return False
            
        success, response = self.run_test(
            "List Users",
            "GET",
            "api/v1/auth/users",
            200
        )
        return success

    def test_list_documents(self):
        """Test list documents"""
        if not self.token:
            print("❌ No token available for documents test")
            return False
            
        success, response = self.run_test(
            "List Documents",
            "GET",
            "api/v1/documents",
            200
        )
        return success

    def test_list_folders(self):
        """Test list folders"""
        if not self.token:
            print("❌ No token available for folders test")
            return False
            
        success, response = self.run_test(
            "List Folders",
            "GET",
            "api/v1/documents/folders",
            200
        )
        return success

    def test_stats(self):
        """Test stats endpoint"""
        if not self.token:
            print("❌ No token available for stats test")
            return False
            
        success, response = self.run_test(
            "Get Statistics",
            "GET",
            "api/v1/stats",
            200
        )
        return success

def main():
    """Run all tests"""
    print("🚀 Starting CRM LIRAH Backend Tests")
    print("=" * 50)
    
    tester = CRMLIRAHTester()
    
    # Test sequence
    tests = [
        ("Health Check", tester.test_health),
        ("Root API", tester.test_root),
        ("Login", tester.test_login),
        ("Get Me", tester.test_get_me),
        ("List Users", tester.test_list_users),
        ("List Documents", tester.test_list_documents),
        ("List Folders", tester.test_list_folders),
        ("Statistics", tester.test_stats),
    ]
    
    for test_name, test_func in tests:
        try:
            test_func()
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {e}")
            tester.failed_tests.append({
                'name': test_name,
                'error': str(e)
            })
    
    # Print summary
    print("\n" + "=" * 50)
    print("📊 TEST SUMMARY")
    print("=" * 50)
    print(f"Tests run: {tester.tests_run}")
    print(f"Tests passed: {tester.tests_passed}")
    print(f"Tests failed: {tester.tests_run - tester.tests_passed}")
    print(f"Success rate: {(tester.tests_passed / tester.tests_run * 100):.1f}%" if tester.tests_run > 0 else "0%")
    
    if tester.failed_tests:
        print("\n❌ FAILED TESTS:")
        for i, failure in enumerate(tester.failed_tests, 1):
            print(f"{i}. {failure['name']}")
            if 'error' in failure:
                print(f"   Error: {failure['error']}")
            else:
                print(f"   Expected: {failure.get('expected')}, Got: {failure.get('actual')}")
    
    return 0 if tester.tests_passed == tester.tests_run else 1

if __name__ == "__main__":
    sys.exit(main())