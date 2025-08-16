import unittest
import requests
import subprocess
import time
import sys
import os
import signal
from typing import Optional

class TestRealServerAPI(unittest.TestCase):
    BASE_URL = "http://127.0.0.1:8080"  # Server runs on 0.0.0.0:8080, access via 127.0.0.1:8080
    server_process: Optional[subprocess.Popen] = None
    
    @classmethod
    def setUpClass(cls):
        """Set up the test environment - check if server is running, if not start it."""
        cls.server_was_running = cls.is_server_running()
        
        if not cls.server_was_running:
            print("Server not running. Starting server...")
            cls.start_server()
            # Wait for server to start
            cls.wait_for_server_start()
        else:
            print("Server is already running. Using existing server.")
    
    @classmethod
    def tearDownClass(cls):
        """Clean up - stop server if we started it."""
        if not cls.server_was_running and cls.server_process:
            print("Stopping server that we started...")
            cls.stop_server()
    
    @classmethod
    def is_server_running(cls) -> bool:
        """Check if the server is already running."""
        try:
            response = requests.get(f"{cls.BASE_URL}/", timeout=2)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False
    
    @classmethod
    def start_server(cls):
        """Start the FastAPI server."""
        try:
            # Start the server process
            cls.server_process = subprocess.Popen(
                [sys.executable, "main.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=os.getcwd()
            )
            print(f"Started server with PID: {cls.server_process.pid}")
        except Exception as e:
            raise Exception(f"Failed to start server: {e}")
    
    @classmethod
    def wait_for_server_start(cls, timeout=30):
        """Wait for the server to start and be ready to accept requests."""
        start_time = time.time()
        while time.time() - start_time < timeout:
            if cls.is_server_running():
                print("Server is ready!")
                return
            time.sleep(1)
        
        # If we get here, server didn't start in time
        if cls.server_process:
            cls.stop_server()
        raise Exception(f"Server failed to start within {timeout} seconds")
    
    @classmethod
    def stop_server(cls):
        """Stop the server process."""
        if cls.server_process:
            try:
                # Try graceful shutdown first
                cls.server_process.terminate()
                try:
                    cls.server_process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    # Force kill if graceful shutdown fails
                    cls.server_process.kill()
                    cls.server_process.wait()
                print("Server stopped successfully.")
            except Exception as e:
                print(f"Error stopping server: {e}")
            finally:
                cls.server_process = None

    def setUp(self):
        """Set up test environment before each test method."""
        # Clear the database by calling a reset endpoint or restart
        # Since we don't have a reset endpoint, we'll work with the existing state
        # In a real scenario, you might want to add a test-only reset endpoint
        pass

    def tearDown(self):
        """Clean up test environment after each test method."""
        # Clean up any test data
        # For demonstration, we'll try to delete any items we might have created
        try:
            # Get all items and delete them
            response = requests.get(f"{self.BASE_URL}/items/")
            if response.status_code == 200:
                items = response.json()
                for item in items:
                    requests.delete(f"{self.BASE_URL}/items/{item['id']}")
        except:
            pass  # Ignore cleanup errors

    def test_read_root(self):
        """Test the root endpoint."""
        response = requests.get(f"{self.BASE_URL}/")
        self.assertEqual(response.status_code, 200)
        expected_data = {"message": "Welcome to the FastAPI Fundamentals Project!"}
        self.assertEqual(response.json(), expected_data)

    def test_get_items_initially(self):
        """Test getting items."""
        response = requests.get(f"{self.BASE_URL}/items/")
        self.assertEqual(response.status_code, 200)
        # We can't guarantee it's empty since other tests might have run
        self.assertIsInstance(response.json(), list)

    def test_create_item_success(self):
        """Test creating a new item successfully."""
        sample_item = {
            "id": 101,
            "name": "Laptop",
            "description": "A powerful laptop for development.",
            "price": 1200.00
        }
        response = requests.post(f"{self.BASE_URL}/items/", json=sample_item)
        
        # Check response status and data
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), sample_item)
        
        # Verify the item was actually added by getting it
        get_response = requests.get(f"{self.BASE_URL}/items/{sample_item['id']}")
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.json(), sample_item)

    def test_create_item_duplicate_id_fails(self):
        """Test creating an item with a duplicate ID fails."""
        item1 = {"id": 201, "name": "Item One", "price": 10.0}
        item2_duplicate_id = {"id": 201, "name": "Item Two", "price": 20.0}

        # Create the first item
        response1 = requests.post(f"{self.BASE_URL}/items/", json=item1)
        self.assertEqual(response1.status_code, 201)

        # Try to create the second item with the same ID
        response2 = requests.post(f"{self.BASE_URL}/items/", json=item2_duplicate_id)
        self.assertEqual(response2.status_code, 400)
        self.assertIn("Item with this ID already exists", response2.json().get("detail", ""))

    def test_get_all_items_after_adding(self):
        """Test getting all items after adding multiple items."""
        item_a = {"id": 301, "name": "Item A", "price": 100.0}
        item_b = {"id": 302, "name": "Item B", "description": "Desc B", "price": 200.0}
        
        # Add items
        response_a = requests.post(f"{self.BASE_URL}/items/", json=item_a)
        response_b = requests.post(f"{self.BASE_URL}/items/", json=item_b)
        self.assertEqual(response_a.status_code, 201)
        self.assertEqual(response_b.status_code, 201)
        
        # Get all items
        response = requests.get(f"{self.BASE_URL}/items/")
        self.assertEqual(response.status_code, 200)
        items_list = response.json()
        
        # Check if our items are in the list
        returned_ids = [item["id"] for item in items_list]
        self.assertIn(item_a["id"], returned_ids)
        self.assertIn(item_b["id"], returned_ids)

    def test_get_item_by_id_success(self):
        """Test getting a specific item by its ID successfully."""
        target_item = {
            "id": 401,
            "name": "Smartphone",
            "description": "Latest model smartphone.",
            "price": 800.00
        }
        
        # Add the item first
        create_response = requests.post(f"{self.BASE_URL}/items/", json=target_item)
        self.assertEqual(create_response.status_code, 201)

        # Get the specific item by ID
        response = requests.get(f"{self.BASE_URL}/items/{target_item['id']}")
        self.assertEqual(response.status_code, 200)
        returned_item = response.json()
        self.assertEqual(returned_item["id"], target_item["id"])
        self.assertEqual(returned_item["name"], target_item["name"])
        self.assertEqual(returned_item["description"], target_item["description"])
        self.assertEqual(returned_item["price"], target_item["price"])

    def test_get_item_by_id_not_found(self):
        """Test getting an item by an ID that doesn't exist."""
        non_existent_id = 99999
        response = requests.get(f"{self.BASE_URL}/items/{non_existent_id}")
        self.assertEqual(response.status_code, 404)
        self.assertIn("Item not found", response.json().get("detail", ""))

    def test_update_item_success(self):
        """Test updating an existing item successfully."""
        original_item = {
            "id": 501,
            "name": "Original Gadget",
            "price": 150.0
        }
        updated_item_data = {
            "id": 501,
            "name": "Updated Gadget",
            "description": "Gadget with new features.",
            "price": 175.50
        }

        # Add the original item
        create_response = requests.post(f"{self.BASE_URL}/items/", json=original_item)
        self.assertEqual(create_response.status_code, 201)

        # Update the item
        response = requests.put(f"{self.BASE_URL}/items/{original_item['id']}", json=updated_item_data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), updated_item_data)

        # Verify the item was updated by getting it
        get_response = requests.get(f"{self.BASE_URL}/items/{original_item['id']}")
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(get_response.json(), updated_item_data)

    def test_update_item_not_found(self):
        """Test updating an item that doesn't exist."""
        update_data = {
            "id": 88888,
            "name": "Ghost Item",
            "price": 99.99
        }
        non_existent_id = 88888
        response = requests.put(f"{self.BASE_URL}/items/{non_existent_id}", json=update_data)
        self.assertEqual(response.status_code, 404)
        self.assertIn("Item not found", response.json().get("detail", ""))

    def test_delete_item_success(self):
        """Test deleting an item successfully."""
        item_to_delete = {
            "id": 601,
            "name": "Item to Remove",
            "price": 25.0
        }

        # Add the item first
        create_response = requests.post(f"{self.BASE_URL}/items/", json=item_to_delete)
        self.assertEqual(create_response.status_code, 201)

        # Verify it exists
        get_response = requests.get(f"{self.BASE_URL}/items/{item_to_delete['id']}")
        self.assertEqual(get_response.status_code, 200)

        # Delete the item
        delete_response = requests.delete(f"{self.BASE_URL}/items/{item_to_delete['id']}")
        self.assertEqual(delete_response.status_code, 204)

        # Verify it's gone
        get_after_delete = requests.get(f"{self.BASE_URL}/items/{item_to_delete['id']}")
        self.assertEqual(get_after_delete.status_code, 404)

    def test_delete_item_not_found(self):
        """Test deleting an item that doesn't exist (idempotent behavior)."""
        non_existent_id = 77777
        response = requests.delete(f"{self.BASE_URL}/items/{non_existent_id}")
        # DELETE should be idempotent and return 204 even if item doesn't exist
        self.assertEqual(response.status_code, 204)

if __name__ == '__main__':
    # Ensure requests library is available
    try:
        import requests
    except ImportError:
        print("Error: 'requests' library is required for real server testing.")
        print("Install it with: pip install requests")
        sys.exit(1)
    
    # Create a test suite and runner for detailed results
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestRealServerAPI)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Print custom summary
    print(f"\n--- Test Results Summary ---")
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    
    if result.wasSuccessful():
        print("Overall result: SUCCESSFUL")
        sys.exit(0)
    else:
        print("Overall result: FAILED")
        if result.failures:
            print("\nFailures:")
            for test, traceback in result.failures:
                print(f"  {test}: {traceback}")
        if result.errors:
            print("\nErrors:")
            for test, traceback in result.errors:
                print(f"  {test}: {traceback}")
        sys.exit(1)