import requests
import sys
import json
from datetime import datetime
import time

class SEOFormAPITester:
    def __init__(self, base_url="https://seo-form-webhooks.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.submission_id = None

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}" if endpoint else self.api_url
        if headers is None:
            headers = {'Content-Type': 'application/json'}

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=30)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=30)

            print(f"   Status Code: {response.status_code}")
            
            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Expected {expected_status}, got {response.status_code}")
                try:
                    response_data = response.json()
                    print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
                    return True, response_data
                except:
                    return True, response.text
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                print(f"   Response: {response.text[:200]}...")
                return False, {}

        except requests.exceptions.Timeout:
            print(f"❌ Failed - Request timed out after 30 seconds")
            return False, {}
        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_root_endpoint(self):
        """Test GET /api/ endpoint"""
        return self.run_test(
            "Root API Endpoint",
            "GET",
            "",
            200
        )

    def test_create_status_check(self):
        """Test POST /api/status endpoint"""
        test_data = {
            "client_name": f"test_client_{datetime.now().strftime('%H%M%S')}"
        }
        return self.run_test(
            "Create Status Check",
            "POST",
            "status",
            200,
            data=test_data
        )

    def test_get_status_checks(self):
        """Test GET /api/status endpoint"""
        return self.run_test(
            "Get Status Checks",
            "GET",
            "status",
            200
        )

    def test_submit_seo_form(self):
        """Test POST /api/seo-form endpoint with valid data"""
        test_data = {
            "topic": "How to Improve Website SEO in 2024",
            "description": "A comprehensive guide on modern SEO techniques and best practices for improving website visibility in search engines.",
            "mode": "How-to Guide",
            "tone": "Professional",
            "audience": "Digital marketers and website owners",
            "sectionsInclude": "Introduction, On-page SEO, Technical SEO, Content optimization",
            "sectionsExclude": "Paid advertising, Social media marketing",
            "instructions": "Focus on actionable tips and include recent algorithm updates",
            "fullName": "Test User",
            "email": "test@example.com"
        }
        
        success, response = self.run_test(
            "Submit SEO Form",
            "POST",
            "seo-form",
            200,
            data=test_data
        )
        
        if success and isinstance(response, dict) and 'submissionId' in response:
            self.submission_id = response['submissionId']
            print(f"   Submission ID: {self.submission_id}")
        
        return success, response

    def test_submit_seo_form_invalid_email(self):
        """Test POST /api/seo-form endpoint with invalid email"""
        test_data = {
            "topic": "Test Topic",
            "description": "Test description",
            "mode": "How-to Guide",
            "tone": "Professional",
            "audience": "Test audience",
            "sectionsInclude": "Test sections",
            "sectionsExclude": "Test exclude",
            "instructions": "Test instructions",
            "fullName": "Test User",
            "email": "invalid-email"  # Invalid email format
        }
        
        return self.run_test(
            "Submit SEO Form with Invalid Email",
            "POST",
            "seo-form",
            422,  # Expecting validation error
            data=test_data
        )

    def test_submit_seo_form_missing_fields(self):
        """Test POST /api/seo-form endpoint with missing required fields"""
        test_data = {
            "topic": "Test Topic",
            # Missing required fields
        }
        
        return self.run_test(
            "Submit SEO Form with Missing Fields",
            "POST",
            "seo-form",
            422,  # Expecting validation error
            data=test_data
        )

    def test_get_all_seo_submissions(self):
        """Test GET /api/seo-form endpoint"""
        return self.run_test(
            "Get All SEO Submissions",
            "GET",
            "seo-form",
            200
        )

    def test_get_seo_submission_by_id(self):
        """Test GET /api/seo-form/{id} endpoint"""
        if not self.submission_id:
            print("⚠️  Skipping - No submission ID available")
            return True, {}
        
        return self.run_test(
            f"Get SEO Submission by ID",
            "GET",
            f"seo-form/{self.submission_id}",
            200
        )

    def test_get_seo_submission_invalid_id(self):
        """Test GET /api/seo-form/{id} endpoint with invalid ID"""
        return self.run_test(
            "Get SEO Submission with Invalid ID",
            "GET",
            "seo-form/invalid-id-12345",
            404
        )

    def run_all_tests(self):
        """Run all API tests"""
        print("🚀 Starting SEO Form API Tests")
        print(f"📍 Base URL: {self.base_url}")
        print("=" * 60)

        # Test basic endpoints
        self.test_root_endpoint()
        
        # Test status check endpoints
        self.test_create_status_check()
        self.test_get_status_checks()
        
        # Test SEO form endpoints
        self.test_submit_seo_form()
        time.sleep(1)  # Brief pause to ensure submission is processed
        
        self.test_get_all_seo_submissions()
        self.test_get_seo_submission_by_id()
        
        # Test error cases
        self.test_submit_seo_form_invalid_email()
        self.test_submit_seo_form_missing_fields()
        self.test_get_seo_submission_invalid_id()

        # Print final results
        print("\n" + "=" * 60)
        print(f"📊 Test Results: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return 0
        else:
            print(f"⚠️  {self.tests_run - self.tests_passed} tests failed")
            return 1

def main():
    tester = SEOFormAPITester()
    return tester.run_all_tests()

if __name__ == "__main__":
    sys.exit(main())