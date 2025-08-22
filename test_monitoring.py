#!/usr/bin/env python3
"""
Test script for ServiceNow ticket monitoring functionality.
This script demonstrates the new features without requiring real ServiceNow credentials.
"""

import os
import time
from datetime import datetime
from main import (
    add_ticket_to_monitoring,
    list_monitored_tickets,
    check_and_notify_status_changes,
    remove_ticket_from_monitoring,
    start_status_monitoring
)

def test_monitoring_features():
    """Test the monitoring functionality in dry-run mode"""
    
    print("🧪 Testing ServiceNow Ticket Monitoring Features")
    print("=" * 50)
    
    # Ensure we're in dry-run mode
    os.environ["DRY_RUN"] = "true"
    
    # Test 1: Add tickets to monitoring
    print("\n1. Adding test tickets to monitoring...")
    test_tickets = ["INC0010001", "INC0010002", "INC0010003"]
    
    for ticket in test_tickets:
        add_ticket_to_monitoring(ticket)
    
    # Test 2: List monitored tickets
    print("\n2. Listing monitored tickets...")
    list_monitored_tickets()
    
    # Test 3: Simulate status check
    print("\n3. Simulating status check...")
    check_and_notify_status_changes()
    
    # Test 4: Show updated status
    print("\n4. Updated monitoring status...")
    list_monitored_tickets()
    
    # Test 5: Remove a ticket from monitoring
    print("\n5. Removing ticket from monitoring...")
    remove_ticket_from_monitoring("INC0010002")
    
    # Test 6: Final status
    print("\n6. Final monitoring status...")
    list_monitored_tickets()
    
    print("\n✅ All tests completed successfully!")
    print("\nTo test continuous monitoring, run:")
    print("  python -c \"from main import start_status_monitoring; start_status_monitoring()\"")

def test_email_templates():
    """Test email template generation"""
    
    print("\n📧 Testing Email Templates")
    print("=" * 30)
    
    from main import (
        send_status_change_notification,
        send_resolution_notification,
        send_feedback_survey,
        send_closure_notification
    )
    
    # Test status change notification
    print("\n1. Status Change Notification:")
    result = send_status_change_notification(
        "test@example.com", 
        "INC0010001", 
        "New", 
        "In Progress",
        "Issue is being investigated"
    )
    print(f"   Result: {result}")
    
    # Test resolution notification
    print("\n2. Resolution Notification:")
    result = send_resolution_notification(
        "test@example.com",
        "INC0010001",
        "User account unlocked and password reset"
    )
    print(f"   Result: {result}")
    
    # Test feedback survey
    print("\n3. Feedback Survey:")
    result = send_feedback_survey("test@example.com", "INC0010001")
    print(f"   Result: {result}")
    
    # Test closure notification
    print("\n4. Closure Notification:")
    result = send_closure_notification("test@example.com", "INC0010001")
    print(f"   Result: {result}")

def test_status_mapping():
    """Test ServiceNow status code mapping"""
    
    print("\n📊 Testing Status Code Mapping")
    print("=" * 30)
    
    from main import get_incident_status
    
    # Test with dry-run mode
    os.environ["DRY_RUN"] = "true"
    
    test_ticket = "INC0010001"
    status = get_incident_status(test_ticket)
    
    print(f"Ticket: {test_ticket}")
    print(f"Status Code: {status['state']}")
    print(f"Status Label: {status['state_label']}")
    print(f"Resolution Notes: {status.get('resolution_notes', 'None')}")
    print(f"Closed At: {status.get('closed_at', 'Not closed')}")

if __name__ == "__main__":
    print("🚀 ServiceNow Monitoring Test Suite")
    print("This script tests the new monitoring features in dry-run mode.")
    print("No real API calls or emails will be sent.\n")
    
    try:
        # Run all tests
        test_monitoring_features()
        test_email_templates()
        test_status_mapping()
        
        print("\n🎉 All tests passed!")
        print("\nNext steps:")
        print("1. Configure your .env file with real credentials")
        print("2. Set DRY_RUN=false to enable real functionality")
        print("3. Run the main script to create real tickets")
        print("4. Use start_status_monitoring() for continuous monitoring")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        print("Please check your configuration and try again.")
